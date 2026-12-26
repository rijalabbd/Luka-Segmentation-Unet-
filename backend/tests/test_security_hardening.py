from collections.abc import AsyncGenerator
import io
from types import SimpleNamespace

from fastapi import HTTPException
from PIL import Image
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.core.database import get_db
from app.core.rate_limit import check_rate_limit, reset_rate_limiter
from app.main import app
from app.models.patient import Patient, Visit
from app.services.storage import (
    delete_visit_files,
    generate_stub_binary_mask_png,
    save_visit_files,
    validate_and_orient_image_bytes,
)


@pytest.fixture
async def sec_client() -> AsyncGenerator[AsyncClient, None]:
    test_engine = create_async_engine(settings.resolved_test_database_url, future=True)
    TestSessionLocal = async_sessionmaker(test_engine, expire_on_commit=False, class_=AsyncSession)

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with TestSessionLocal() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    async with TestSessionLocal() as session:
        await session.execute(delete(Visit))
        await session.execute(delete(Patient))
        await session.commit()

    app.dependency_overrides.clear()
    await test_engine.dispose()


async def test_security_headers_on_health(sec_client: AsyncClient) -> None:
    res = await sec_client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.headers.get("x-content-type-options") == "nosniff"
    assert res.headers.get("x-frame-options") == "DENY"
    assert res.headers.get("referrer-policy") == "no-referrer"
    assert res.headers.get("permissions-policy") == "camera=(self), microphone=(), geolocation=()"


async def test_storage_response_disables_shared_caching(sec_client: AsyncClient) -> None:
    img = Image.new("RGB", (32, 32), color=(180, 90, 80))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    mask_bytes = generate_stub_binary_mask_png(64)

    img_rel, mask_rel = save_visit_files("RM-SEC-01", buf.getvalue(), "luka.png", mask_bytes)
    try:
        res = await sec_client.get(f"/api/v1/storage/{img_rel}")
        assert res.status_code == 200
        assert res.headers.get("cache-control") == "private, no-store"
        assert res.headers.get("x-content-type-options") == "nosniff"
    finally:
        delete_visit_files(img_rel, mask_rel)


def test_validate_image_rejects_decompression_bomb(monkeypatch: pytest.MonkeyPatch) -> None:
    img = Image.new("RGB", (64, 64), color=(120, 40, 40))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    raw_bytes = buf.getvalue()

    monkeypatch.setattr(settings, "max_image_pixels", 100)
    try:
        with pytest.raises(ValueError, match="terlalu besar"):
            validate_and_orient_image_bytes(raw_bytes)
    finally:
        Image.MAX_IMAGE_PIXELS = 25_000_000


def test_rate_limiter_enforces_429_and_resets() -> None:
    reset_rate_limiter()
    fake_req = SimpleNamespace(client=SimpleNamespace(host="192.168.1.99"))

    check_rate_limit(fake_req, "upload", max_requests=2, window_seconds=60)  # type: ignore[arg-type]
    check_rate_limit(fake_req, "upload", max_requests=2, window_seconds=60)  # type: ignore[arg-type]

    with pytest.raises(HTTPException) as exc_info:
        check_rate_limit(fake_req, "upload", max_requests=2, window_seconds=60)  # type: ignore[arg-type]

    assert exc_info.value.status_code == 429
    assert exc_info.value.headers is not None
    assert int(exc_info.value.headers["Retry-After"]) >= 1

    reset_rate_limiter()
    check_rate_limit(fake_req, "upload", max_requests=2, window_seconds=60)  # type: ignore[arg-type]
