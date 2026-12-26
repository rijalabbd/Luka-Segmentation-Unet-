import { createRequire } from 'node:module';
import fs from 'node:fs';
import path from 'node:path';

const require = createRequire(import.meta.url);
const { chromium } = require(path.resolve('frontend/node_modules/playwright'));

const BASE_URL = 'http://127.0.0.1:5173';
const CHROME_PATH = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const OUT_DIR = path.resolve('ml/experiments/sk4/screenshots');
const P17_T1 = path.resolve('ml/data/raw/lutseg/Images/Patient_17/P17T_1.jpg');
const P17_T2 = path.resolve('ml/data/raw/lutseg/Images/Patient_17/P17T_2.jpg');
const P10_T1 = path.resolve('ml/data/raw/lutseg/Images/Patient_10/P10T_1.jpg');
const P10_T2 = path.resolve('ml/data/raw/lutseg/Images/Patient_10/P10T_2.jpg');
const INVALID_TXT = path.resolve('ml/experiments/sk4/screenshots/_tmp_invalid_upload.txt');

const modeArgIdx = process.argv.indexOf('--mode');
const MODE = modeArgIdx >= 0 ? process.argv[modeArgIdx + 1] : 'normal';

async function runNormal(page) {
  const PATIENT_ID = 'RM-9401';
  const report = { mode: 'normal', consoleErrors: [] };
  page.on('pageerror', (err) => report.consoleErrors.push(err.message));

  await page.request.delete(`${BASE_URL}/api/v1/patients/${PATIENT_ID}`).catch(() => {});

  try {
    // F1: Formulir pendaftaran pasien baru (dengan informed consent)
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto(`${BASE_URL}/pemeriksaan`, { waitUntil: 'networkidle' });
    await page.locator('#tab-baru').click();
    await page.waitForSelector('#rm');
    await page.locator('#rm').fill(PATIENT_ID);
    await page.locator('#nama').fill('Uji Browser SK4');
    await page.locator('#usia').fill('54');
    await page.locator('#jk').selectOption('Laki-laki');
    await page.locator('#lokasi').fill('Telapak kaki kanan');
    await page.locator('#consent').check();
    await page.waitForTimeout(350);
    await page.screenshot({ path: path.join(OUT_DIR, 'f1_register_1280.png'), fullPage: true });

    await Promise.all([
      page.waitForURL(new RegExp(`/pemeriksaan/${PATIENT_ID}/unggah`)),
      page.locator('#submit-btn').click(),
    ]);
    await page.waitForSelector('#file');
    report.f1_redirect = page.url();

    // F2: Pencarian pasien lama pada tab Pasien Lama
    await page.goto(`${BASE_URL}/pemeriksaan`, { waitUntil: 'networkidle' });
    await page.waitForSelector('#q');
    await page.locator('#q').fill(PATIENT_ID);
    await page.waitForTimeout(400);
    report.f2_count = await page.locator('#count').innerText();
    await page.screenshot({ path: path.join(OUT_DIR, 'f2_search_1280.png'), fullPage: true });

    // F11: Unggah berkas tidak valid (bukan gambar)
    fs.writeFileSync(INVALID_TXT, 'Berkas teks untuk uji validasi F11.', 'utf8');
    await page.goto(`${BASE_URL}/pemeriksaan/${PATIENT_ID}/unggah`, { waitUntil: 'networkidle' });
    await page.waitForSelector('#file');
    await page.locator('#file').setInputFiles(INVALID_TXT);
    await page.waitForSelector('#ferr', { timeout: 5000 });
    await page.waitForTimeout(300);
    report.f11_error_text = await page.locator('#ferr').innerText();
    await page.screenshot({ path: path.join(OUT_DIR, 'f11_invalid_1280.png'), fullPage: true });

    // F3 upload: Halaman unggah foto valid dengan konfirmasi jarak
    await page.goto(`${BASE_URL}/pemeriksaan/${PATIENT_ID}/unggah`, { waitUntil: 'networkidle' });
    await page.waitForSelector('#file');
    await page.locator('#file').setInputFiles(P17_T1);
    await page.locator('#chk').check();
    await page.waitForTimeout(400);
    await page.screenshot({ path: path.join(OUT_DIR, 'f3_upload_1280.png'), fullPage: true });

    // Jalankan segmentasi T1 (P17T_1) dan kalibrasi 4.0 cm
    await Promise.all([
      page.waitForURL(/\/kunjungan\/\d+/),
      page.locator('#run').click(),
    ]);
    await page.waitForSelector('#imgSegmentation');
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
    await page.locator('#bSave').click();
    await page.waitForSelector('#doSave');
    await page.locator('#doSave').click();
    await page.waitForFunction(() => document.querySelector('#chip')?.textContent?.includes('Tersimpan'));
    await page.waitForTimeout(300);

    // Unggah T2 (P17T_2), kalibrasi 2.0 cm, konfirmasi -> tangkap tab Catatan Klinis & Penjelasan untuk Pasien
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
    await page.waitForSelector('#tabsCard');
    await page.waitForTimeout(500);

    report.f6_source = await page.locator('#narrativeSourceLine').innerText();
    await page.locator('#tabsCard').scrollIntoViewIfNeeded();
    await page.waitForTimeout(250);
    await page.locator('#tabsCard').screenshot({ path: path.join(OUT_DIR, 'f6_clinician_card.png') });
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.waitForTimeout(200);
    await page.screenshot({ path: path.join(OUT_DIR, 'f6_followup_fresh_1280.png'), fullPage: true });

    await page.locator('#tab-pasien').click();
    await page.waitForTimeout(350);
    await page.locator('#tabsCard').scrollIntoViewIfNeeded();
    await page.waitForTimeout(200);
    await page.locator('#tabsCard').screenshot({ path: path.join(OUT_DIR, 'f6_patient_card.png') });
    report.f6_patient_visible = await page.locator('#patientNarrativeText').isVisible();
  } finally {
    if (fs.existsSync(INVALID_TXT)) fs.unlinkSync(INVALID_TXT);
    await page.request.delete(`${BASE_URL}/api/v1/patients/${PATIENT_ID}`).catch(() => {});
  }
  console.log(JSON.stringify(report, null, 2));
}

async function runFallback(page) {
  const PATIENT_ID = 'RM-9402';
  const report = { mode: 'fallback', consoleErrors: [] };
  page.on('pageerror', (err) => report.consoleErrors.push(err.message));

  await page.request.delete(`${BASE_URL}/api/v1/patients/${PATIENT_ID}`).catch(() => {});

  try {
    const createResp = await page.request.post(`${BASE_URL}/api/v1/patients`, {
      data: {
        id: PATIENT_ID,
        nama: 'Uji Fallback F12',
        umur: 48,
        jk: 'Laki-laki',
        lokasi: 'Telapak kaki kiri',
        consent: true,
        is_demo: false,
      },
    });
    if (createResp.status() !== 201) {
      throw new Error(`Gagal buat pasien ${PATIENT_ID}: ${createResp.status()} ${await createResp.text()}`);
    }

    // Kunjungan 1 (baseline)
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto(`${BASE_URL}/pemeriksaan/${PATIENT_ID}/unggah`, { waitUntil: 'networkidle' });
    await page.locator('#file').setInputFiles(P10_T1);
    await page.locator('#chk').check();
    await Promise.all([
      page.waitForURL(/\/kunjungan\/\d+/),
      page.locator('#run').click(),
    ]);
    await page.waitForSelector('#imgSegmentation');
    await page.locator('#bSave').click();
    await page.waitForSelector('#doSave');
    await page.locator('#doSave').click();
    await page.waitForFunction(() => document.querySelector('#chip')?.textContent?.includes('Tersimpan'));
    await page.waitForTimeout(300);

    // Kunjungan 2 (follow-up tanpa kunci LLM -> template_fallback)
    await page.goto(`${BASE_URL}/pemeriksaan/${PATIENT_ID}/unggah`, { waitUntil: 'networkidle' });
    await page.locator('#file').setInputFiles(P10_T2);
    await page.locator('#chk').check();
    await Promise.all([
      page.waitForURL(/\/kunjungan\/\d+/),
      page.locator('#run').click(),
    ]);
    await page.waitForSelector('#imgSegmentation');
    await page.locator('#bSave').click();
    await page.waitForSelector('#doSave');
    await page.locator('#doSave').click();
    await page.waitForFunction(() => document.querySelector('#chip')?.textContent?.includes('Tersimpan'));
    await page.waitForSelector('#tabsCard');
    await page.waitForTimeout(500);

    const srcText = await page.locator('#narrativeSourceLine').innerText();
    report.f12_source = srcText;
    if (!srcText.toLowerCase().includes('templat sistem')) {
      throw new Error(`Expected fallback label 'templat sistem', got: ${srcText}`);
    }

    await page.locator('#tabsCard').scrollIntoViewIfNeeded();
    await page.waitForTimeout(200);
    await page.locator('#tabsCard').screenshot({ path: path.join(OUT_DIR, 'f12_fallback_card.png') });
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.waitForTimeout(200);
    await page.screenshot({ path: path.join(OUT_DIR, 'f12_fallback_1280.png'), fullPage: true });
  } finally {
    await page.request.delete(`${BASE_URL}/api/v1/patients/${PATIENT_ID}`).catch(() => {});
  }
  console.log(JSON.stringify(report, null, 2));
}

async function runF1Only(page) {
  const PATIENT_ID = 'RM-9401';
  await page.setViewportSize({ width: 1280, height: 980 });
  await page.goto(`${BASE_URL}/pemeriksaan`, { waitUntil: 'networkidle' });
  await page.locator('#tab-baru').click();
  await page.waitForSelector('#rm');
  await page.locator('#rm').fill(PATIENT_ID);
  await page.locator('#nama').fill('Uji Browser SK4');
  await page.locator('#usia').fill('54');
  await page.locator('#jk').selectOption('Laki-laki');
  await page.locator('#lokasi').fill('Telapak kaki kanan');
  await page.locator('#consent').check();
  await page.evaluate(() => {
    if (document.activeElement && typeof document.activeElement.blur === 'function') {
      document.activeElement.blur();
    }
    window.scrollTo(0, 0);
  });
  await page.waitForTimeout(450);
  await page.screenshot({ path: path.join(OUT_DIR, 'f1_register_1280.png'), fullPage: true });
  console.log('SAVED clean f1_register_1280.png');
}

async function main() {
  fs.mkdirSync(OUT_DIR, { recursive: true });
  const browser = await chromium.launch({
    executablePath: CHROME_PATH,
    headless: true,
  });
  try {
    const context = await browser.newContext({ viewport: { width: 1280, height: 800 } });
    const page = await context.newPage();
    if (MODE === 'fallback') {
      await runFallback(page);
    } else if (MODE === 'f1only') {
      await runF1Only(page);
    } else {
      await runNormal(page);
    }
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
