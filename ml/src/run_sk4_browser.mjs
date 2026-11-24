import { createRequire } from 'node:module';
import fs from 'node:fs';
import path from 'node:path';

const require = createRequire(import.meta.url);
const { chromium } = require(path.resolve('frontend/node_modules/playwright'));

const BASE_URL = 'http://127.0.0.1:5173';
const CHROME_PATH = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const OUT_DIR = path.resolve('ml/experiments/sk4/screenshots');
const P17_T1 = path.resolve('C:/kuliah/projek akhir/luka proto/dataset/Images/Patient_17/P17T_1.jpg');
const P17_T2 = path.resolve('C:/kuliah/projek akhir/luka proto/dataset/Images/Patient_17/P17T_2.jpg');
const PATIENT_ID = 'RM-9401';

async function captureBothViewports(page, namePrefix) {
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.waitForTimeout(350);
  const overflow1280 = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth + 1,
  );
  await page.screenshot({ path: path.join(OUT_DIR, `${namePrefix}_1280.png`), fullPage: true });

  await page.setViewportSize({ width: 375, height: 812 });
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.waitForTimeout(350);
  const overflow375 = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth + 1,
  );
  await page.screenshot({ path: path.join(OUT_DIR, `${namePrefix}_375.png`), fullPage: true });

  await page.setViewportSize({ width: 1280, height: 800 });
  await page.waitForTimeout(150);
  return { overflow1280, overflow375 };
}

async function run() {
  fs.mkdirSync(OUT_DIR, { recursive: true });
  const browser = await chromium.launch({
    executablePath: CHROME_PATH,
    headless: true,
  });

  const consoleErrors = [];
  const report = {};

  try {
    const context = await browser.newContext({ viewport: { width: 1280, height: 800 } });
    const page = await context.newPage();
    page.on('pageerror', (err) => consoleErrors.push(err.message));

    // Bersihkan pasien sementara jika masih ada sisa sebelumnya
    await page.request.delete(`${BASE_URL}/api/v1/patients/${PATIENT_ID}`).catch(() => {});

    // Buat pasien non-demo sementara RM-9401 via API
    const createResp = await page.request.post(`${BASE_URL}/api/v1/patients`, {
      data: {
        id: PATIENT_ID,
        nama: 'Uji Browser SK4',
        umur: 54,
        jk: 'Laki-laki',
        lokasi: 'Telapak kaki kanan',
        consent: true,
        is_demo: false,
      },
    });
    if (createResp.status() !== 201) {
      throw new Error(`Gagal buat pasien sementara: ${createResp.status()} ${await createResp.text()}`);
    }

    // F3: Unggah foto kunjungan 1 -> draf
    await page.goto(`${BASE_URL}/pemeriksaan/${PATIENT_ID}/unggah`, { waitUntil: 'networkidle' });
    await page.locator('#file').setInputFiles(P17_T1);
    await page.locator('#chk').check();
    await Promise.all([
      page.waitForURL(/\/kunjungan\/\d+/),
      page.locator('#run').click(),
    ]);
    await page.waitForSelector('#imgSegmentation');
    await page.waitForTimeout(400);
    report.f3_chip = await page.locator('#chip').innerText();
    report.f3_overflow = await captureBothViewports(page, 'f3_draft');

    // F4: Foto Ulang (buang draf dan unggah ulang)
    await page.locator('#bDiscard').click();
    await page.waitForSelector('#doDiscard');
    await Promise.all([
      page.waitForURL(new RegExp(`/pemeriksaan/${PATIENT_ID}/unggah`)),
      page.locator('#doDiscard').click(),
    ]);
    await page.locator('#file').setInputFiles(P17_T1);
    await page.locator('#chk').check();
    await Promise.all([
      page.waitForURL(/\/kunjungan\/\d+/),
      page.locator('#run').click(),
    ]);
    await page.waitForSelector('#imgSegmentation');
    report.f4_redirected_url = page.url();

    // F7: Kalibrasi 2 titik pada P17T_1 (420.70, 126.47 -> 572.85, 121.22; 4.0 cm)
    await page.locator('#calbox > summary').click();
    await page.locator('details.cal-tech > summary').click();
    await page.locator('#calX1').fill('420.70');
    await page.locator('#calY1').fill('126.47');
    await page.locator('#calX2').fill('572.85');
    await page.locator('#calY2').fill('121.22');
    await page.locator('#calPresetCustom').click();
    await page.locator('#calLen').fill('4');
    await page.locator('#calApply').click();
    await page.waitForFunction(() => document.querySelector('#calChip')?.textContent?.includes('Sudah diterapkan'));
    report.f7_area_cm2 = await page.locator('#oArea').innerText();
    report.f7_overflow = await captureBothViewports(page, 'f7_calibration');

    // F5: Konfirmasi baseline kunjungan 1
    await page.locator('#bSave').click();
    await page.waitForSelector('#doSave');
    await page.locator('#doSave').click();
    await page.waitForFunction(() => document.querySelector('#chip')?.textContent?.includes('Tersimpan'));
    await page.waitForTimeout(400);
    report.f5_chip = await page.locator('#chip').innerText();
    report.f5_overflow = await captureBothViewports(page, 'f5_baseline');

    // F6: Unggah + kalibrasi + konfirmasi kunjungan 2 (P17T_2: 438.52, 146.84 -> 578.10, 135.76; 2.0 cm)
    await page.goto(`${BASE_URL}/pemeriksaan/${PATIENT_ID}/unggah`, { waitUntil: 'networkidle' });
    await page.locator('#file').setInputFiles(P17_T2);
    await page.locator('#chk').check();
    await Promise.all([
      page.waitForURL(/\/kunjungan\/\d+/),
      page.locator('#run').click(),
    ]);
    await page.waitForSelector('#imgSegmentation');
    await page.locator('#calbox > summary').click();
    await page.locator('details.cal-tech > summary').click();
    await page.locator('#calX1').fill('438.52');
    await page.locator('#calY1').fill('146.84');
    await page.locator('#calX2').fill('578.10');
    await page.locator('#calY2').fill('135.76');
    await page.getByRole('button', { name: '2 cm', exact: true }).click();
    await page.locator('#calApply').click();
    await page.waitForFunction(() => document.querySelector('#calChip')?.textContent?.includes('Sudah diterapkan'));
    await page.locator('#bSave').click();
    await page.waitForSelector('#doSave');
    await page.locator('#doSave').click();
    await page.waitForFunction(() => document.querySelector('#chip')?.textContent?.includes('Tersimpan'));
    await page.waitForTimeout(450);
    report.f6_chip = await page.locator('#chip').innerText();
    report.f6_overflow = await captureBothViewports(page, 'f6_followup');

    // F8: Riwayat pasien (grafik PAC dan tabel kunjungan)
    await Promise.all([
      page.waitForURL(new RegExp(`/pasien/${PATIENT_ID}`)),
      page.locator('#btnHistory').click(),
    ]);
    await page.waitForSelector('table');
    await page.waitForTimeout(450);
    report.f8_rows = await page.locator('tbody tr').count();
    report.f8_overflow = await captureBothViewports(page, 'f8_history');

    // Bersihkan pasien sementara
    await page.request.delete(`${BASE_URL}/api/v1/patients/${PATIENT_ID}`);
    report.consoleErrors = consoleErrors;
    console.log(JSON.stringify(report, null, 2));
  } finally {
    await browser.close();
  }
}

run().catch((err) => {
  console.error(err);
  process.exit(1);
});
