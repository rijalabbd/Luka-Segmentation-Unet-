import { createRequire } from 'node:module';
import fs from 'node:fs';
import path from 'node:path';

const require = createRequire(import.meta.url);
const { chromium } = require(path.resolve('frontend/node_modules/playwright'));

const BASE_URL = 'http://127.0.0.1:5173';
const CHROME_PATH = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const OUT_DIR = path.resolve('ml/experiments/sk4/screenshots_hd');
const P17_T1 = path.resolve('ml/data/raw/lutseg/Images/Patient_17/P17T_1.jpg');
const P17_T2 = path.resolve('ml/data/raw/lutseg/Images/Patient_17/P17T_2.jpg');
const P10_T1 = path.resolve('ml/data/raw/lutseg/Images/Patient_10/P10T_1.jpg');
const P10_T2 = path.resolve('ml/data/raw/lutseg/Images/Patient_10/P10T_2.jpg');
const INVALID_TXT = path.join(OUT_DIR, '_tmp_invalid_upload.txt');

const modeArgIdx = process.argv.indexOf('--mode');
const MODE = modeArgIdx >= 0 ? process.argv[modeArgIdx + 1] : 'normal';

async function blurAndTop(page) {
  await page.evaluate(() => {
    if (document.activeElement && typeof document.activeElement.blur === 'function') {
      document.activeElement.blur();
    }
    window.scrollTo(0, 0);
  });
  await page.waitForTimeout(350);
}

async function waitToastGone(page) {
  await page.waitForFunction(() => !document.querySelector('.toast'), { timeout: 8000 }).catch(() => {});
  await page.waitForTimeout(150);
}

async function runNormal(browser) {
  const PATIENT_ID = 'RM-9401';
  const context = await browser.newContext({
    viewport: { width: 1280, height: 900 },
    deviceScaleFactor: 2,
  });
  const page = await context.newPage();
  const consoleErrors = [];
  page.on('pageerror', (err) => consoleErrors.push(err.message));

  await page.request.delete(`${BASE_URL}/api/v1/patients/${PATIENT_ID}`).catch(() => {});

  try {
    // 1) F1 Register form (2x Retina)
    await page.goto(`${BASE_URL}/pemeriksaan`, { waitUntil: 'networkidle' });
    await page.locator('#tab-baru').click();
    await page.waitForSelector('#rm');
    await page.locator('#rm').fill(PATIENT_ID);
    await page.locator('#nama').fill('Uji Browser SK4');
    await page.locator('#usia').fill('54');
    await page.locator('#jk').selectOption('Laki-laki');
    await page.locator('#lokasi').fill('Telapak kaki kanan');
    await page.locator('#consent').check();
    await blurAndTop(page);
    await page.screenshot({ path: path.join(OUT_DIR, 'f1_register_hd_raw.png'), fullPage: true });
    console.log('SAVED f1_register_hd_raw.png');

    // Submit -> redirect to unggah
    await Promise.all([
      page.waitForURL(new RegExp(`/pemeriksaan/${PATIENT_ID}/unggah`)),
      page.locator('#submit-btn').click(),
    ]);
    await page.waitForSelector('#file');

    // 2) F2 Search patient (2x Retina)
    await page.goto(`${BASE_URL}/pemeriksaan`, { waitUntil: 'networkidle' });
    await page.waitForSelector('#q');
    await page.locator('#q').fill(PATIENT_ID);
    await page.waitForTimeout(350);
    await blurAndTop(page);
    await page.screenshot({ path: path.join(OUT_DIR, 'f2_search_hd_raw.png'), fullPage: true });
    console.log('SAVED f2_search_hd_raw.png');

    // 3) F11 Invalid non-image upload (2x Retina)
    fs.writeFileSync(INVALID_TXT, 'Berkas teks untuk uji validasi F11.', 'utf8');
    await page.goto(`${BASE_URL}/pemeriksaan/${PATIENT_ID}/unggah`, { waitUntil: 'networkidle' });
    await page.waitForSelector('#file');
    await page.locator('#file').setInputFiles(INVALID_TXT);
    await page.waitForSelector('#ferr', { timeout: 5000 });
    await blurAndTop(page);
    await page.screenshot({ path: path.join(OUT_DIR, 'f11_invalid_hd_raw.png'), fullPage: true });
    console.log('SAVED f11_invalid_hd_raw.png');

    // 4) F3 Valid upload screen with photo preview & checked guide (2x Retina)
    await page.goto(`${BASE_URL}/pemeriksaan/${PATIENT_ID}/unggah`, { waitUntil: 'networkidle' });
    await page.locator('#file').setInputFiles(P17_T1);
    await page.locator('#chk').check();
    await blurAndTop(page);
    await page.screenshot({ path: path.join(OUT_DIR, 'f3_upload_hd_raw.png'), fullPage: true });
    console.log('SAVED f3_upload_hd_raw.png');

    // 5) F3 Draft overlay (2x Retina)
    await Promise.all([
      page.waitForURL(/\/kunjungan\/\d+/),
      page.locator('#run').click(),
    ]);
    await page.waitForSelector('#imgSegmentation', { timeout: 25000 });
    await blurAndTop(page);
    await page.screenshot({ path: path.join(OUT_DIR, 'f3_draft_hd_raw.png'), fullPage: true });
    console.log('SAVED f3_draft_hd_raw.png');

    // 6) F7 Calibration 4.0 cm expanded (2x Retina)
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
    await waitToastGone(page);
    await blurAndTop(page);
    await page.screenshot({ path: path.join(OUT_DIR, 'f7_calibration_hd_raw.png'), fullPage: true });
    console.log('SAVED f7_calibration_hd_raw.png');

    // 7) F5 Baseline confirmed (2x Retina)
    await page.locator('#bSave').click();
    await page.waitForSelector('#doSave');
    await page.locator('#doSave').click();
    await page.waitForFunction(() => document.querySelector('#chip')?.textContent?.includes('Tersimpan'), { timeout: 15000 });
    await waitToastGone(page);
    await blurAndTop(page);
    await page.screenshot({ path: path.join(OUT_DIR, 'f5_baseline_hd_raw.png'), fullPage: true });
    console.log('SAVED f5_baseline_hd_raw.png');

    // 8) F6 Follow-up T2 (calibrated 2.0 cm) + dual narrative tabs (2x Retina)
    await page.goto(`${BASE_URL}/pemeriksaan/${PATIENT_ID}/unggah`, { waitUntil: 'networkidle' });
    await page.locator('#file').setInputFiles(P17_T2);
    await page.locator('#chk').check();
    await Promise.all([
      page.waitForURL(/\/kunjungan\/\d+/),
      page.locator('#run').click(),
    ]);
    await page.waitForSelector('#imgSegmentation', { timeout: 25000 });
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
    await page.waitForFunction(() => document.querySelector('#chip')?.textContent?.includes('Tersimpan'), { timeout: 20000 });
    await page.waitForSelector('#tabsCard');
    await waitToastGone(page);
    await blurAndTop(page);
    await page.screenshot({ path: path.join(OUT_DIR, 'f6_followup_hd_raw.png'), fullPage: true });
    console.log('SAVED f6_followup_hd_raw.png');

    await page.locator('#tabsCard').scrollIntoViewIfNeeded();
    await page.waitForTimeout(250);
    await page.locator('#tabsCard').screenshot({ path: path.join(OUT_DIR, 'f6_clinician_hd.png') });
    console.log('SAVED f6_clinician_hd.png');

    await page.locator('#tab-pasien').click();
    await page.waitForTimeout(300);
    await page.locator('#tabsCard').scrollIntoViewIfNeeded();
    await page.waitForTimeout(200);
    await page.locator('#tabsCard').screenshot({ path: path.join(OUT_DIR, 'f6_patient_hd.png') });
    console.log('SAVED f6_patient_hd.png');

    // Mobile follow-up (375x812, 2x Retina -> 750x1624 crisp phone screen)
    await page.setViewportSize({ width: 375, height: 812 });
    await blurAndTop(page);
    await page.screenshot({ path: path.join(OUT_DIR, 'f6_mobile_hd_raw.png'), fullPage: false });
    console.log('SAVED f6_mobile_hd_raw.png');

    // 9) F8 History desktop & mobile (2x Retina)
    await page.setViewportSize({ width: 1280, height: 900 });
    await page.goto(`${BASE_URL}/pasien/${PATIENT_ID}`, { waitUntil: 'networkidle' });
    await page.waitForSelector('section[aria-labelledby="t-table"] tbody tr');
    await blurAndTop(page);
    await page.screenshot({ path: path.join(OUT_DIR, 'f8_history_hd_raw.png'), fullPage: true });
    console.log('SAVED f8_history_hd_raw.png');

    await page.setViewportSize({ width: 375, height: 812 });
    await blurAndTop(page);
    await page.screenshot({ path: path.join(OUT_DIR, 'f8_mobile_hd_raw.png'), fullPage: false });
    console.log('SAVED f8_mobile_hd_raw.png');

    console.log('PASS_A_CONSOLE_ERRORS:', consoleErrors.length);
  } finally {
    if (fs.existsSync(INVALID_TXT)) fs.unlinkSync(INVALID_TXT);
    await page.request.delete(`${BASE_URL}/api/v1/patients/${PATIENT_ID}`).catch(() => {});
    await context.close();
  }
}

async function runFallback(browser) {
  const PATIENT_ID = 'RM-9402';
  const context = await browser.newContext({
    viewport: { width: 1280, height: 900 },
    deviceScaleFactor: 2,
  });
  const page = await context.newPage();
  await page.request.delete(`${BASE_URL}/api/v1/patients/${PATIENT_ID}`).catch(() => {});

  try {
    const r = await page.request.post(`${BASE_URL}/api/v1/patients`, {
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
    if (r.status() !== 201) throw new Error(`Create failed: ${r.status()}`);

    // T1 baseline
    await page.goto(`${BASE_URL}/pemeriksaan/${PATIENT_ID}/unggah`, { waitUntil: 'networkidle' });
    await page.locator('#file').setInputFiles(P10_T1);
    await page.locator('#chk').check();
    await Promise.all([
      page.waitForURL(/\/kunjungan\/\d+/),
      page.locator('#run').click(),
    ]);
    await page.waitForSelector('#imgSegmentation', { timeout: 25000 });
    await page.locator('#bSave').click();
    await page.waitForSelector('#doSave');
    await page.locator('#doSave').click();
    await page.waitForFunction(() => document.querySelector('#chip')?.textContent?.includes('Tersimpan'), { timeout: 15000 });

    // T2 follow-up (fallback template)
    await page.goto(`${BASE_URL}/pemeriksaan/${PATIENT_ID}/unggah`, { waitUntil: 'networkidle' });
    await page.locator('#file').setInputFiles(P10_T2);
    await page.locator('#chk').check();
    await Promise.all([
      page.waitForURL(/\/kunjungan\/\d+/),
      page.locator('#run').click(),
    ]);
    await page.waitForSelector('#imgSegmentation', { timeout: 25000 });
    await page.locator('#bSave').click();
    await page.waitForSelector('#doSave');
    await page.locator('#doSave').click();
    await page.waitForFunction(() => document.querySelector('#chip')?.textContent?.includes('Tersimpan'), { timeout: 15000 });
    await page.waitForSelector('#tabsCard');
    await waitToastGone(page);

    const srcText = await page.locator('#narrativeSourceLine').innerText();
    console.log('F12_SOURCE:', srcText);
    if (!srcText.toLowerCase().includes('templat sistem')) {
      throw new Error(`Expected fallback template label, got: ${srcText}`);
    }
    await page.locator('#tabsCard').scrollIntoViewIfNeeded();
    await page.waitForTimeout(250);
    await page.locator('#tabsCard').screenshot({ path: path.join(OUT_DIR, 'f12_fallback_hd.png') });
    console.log('SAVED f12_fallback_hd.png');
  } finally {
    await page.request.delete(`${BASE_URL}/api/v1/patients/${PATIENT_ID}`).catch(() => {});
    await context.close();
  }
}

async function main() {
  fs.mkdirSync(OUT_DIR, { recursive: true });
  const browser = await chromium.launch({ executablePath: CHROME_PATH, headless: true });
  try {
    if (MODE === 'fallback') await runFallback(browser);
    else await runNormal(browser);
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
