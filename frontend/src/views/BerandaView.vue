<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { checkServerHealth } from '@/api/patients'
import AreaComparisonBars from '@/components/AreaComparisonBars.vue'
import TrendBadge from '@/components/TrendBadge.vue'
import type { VisitRecord } from '@/types/patient'
import { buildH5Verdict } from '@/utils/h5Summary'

const serverOnline = ref<boolean | null>(null)
const healthLabel = ref('Memeriksa server...')

const PREVIEW_VISIT_BASE: Omit<
  VisitRecord,
  'id' | 'visit_date' | 'visit_index' | 'n_wound_px' | 'area_pct' | 'delta_area' | 'pac' | 'trend_status' | 'pac_rel' | 'pac_basis'
> = {
  patient_id: 'contoh',
  status: 'final',
  image_path: null,
  mask_path: null,
  overlay_path: null,
  distance_confirmed: true,
  confirm_zero_area: false,
  measure_mode: 'relative',
  img_width_px: null,
  img_height_px: null,
  calib_x1: null,
  calib_y1: null,
  calib_x2: null,
  calib_y2: null,
  calib_length_cm: null,
  scale_cm_per_px: null,
  area_cm2: null,
  pac_cm2: null,
  warnings: null,
  preview: null,
  clinician_notes: null,
  patient_narrative: null,
  narrative_source: null,
  created_at: '2026-10-01T00:00:00Z',
  confirmed_at: '2026-10-01T00:00:00Z',
}

const PREVIEW_SAMPLE_VISITS: VisitRecord[] = [
  {
    ...PREVIEW_VISIT_BASE,
    id: 1,
    visit_date: '2026-10-01',
    visit_index: 1,
    n_wound_px: 3277,
    area_pct: 5.0,
    delta_area: null,
    pac: null,
    trend_status: null,
    pac_rel: null,
    pac_basis: null,
  },
  {
    ...PREVIEW_VISIT_BASE,
    id: 2,
    visit_date: '2026-10-15',
    visit_index: 2,
    n_wound_px: 2294,
    area_pct: 3.5,
    delta_area: -1.5,
    pac: 30.0,
    trend_status: 'menurun',
    pac_rel: 30.0,
    pac_basis: 'relative',
  },
]

const previewVerdict = computed(() => buildH5Verdict(PREVIEW_SAMPLE_VISITS))

onMounted(() => {
  document.title = 'Beranda · WoundAI'
  checkServerHealth()
    .then((h) => {
      serverOnline.value = h.status === 'ok'
      healthLabel.value = h.status === 'ok' ? 'Server terhubung' : 'Server tidak terhubung'
    })
    .catch(() => {
      serverOnline.value = false
      healthLabel.value = 'Server tidak terhubung'
    })
})
</script>

<template>
  <div class="h1-page">
    <a class="skip-link" href="#konten">Lewati ke konten utama</a>

    <header class="topbar">
      <div class="topbar-in">
        <RouterLink class="brand" to="/" aria-label="WoundAI, ke Beranda">
          <span class="brand-mark" aria-hidden="true">+</span>
          <span>
            <span class="brand-name">WoundAI</span>
            <span class="brand-sub">Pemantauan Ulkus Kusta</span>
          </span>
        </RouterLink>

        <div class="topright">
          <nav class="topnav" aria-label="Navigasi utama">
            <RouterLink to="/" aria-current="page">Beranda</RouterLink>
            <RouterLink to="/pemeriksaan">Pemeriksaan</RouterLink>
          </nav>

          <span
            class="server-pill"
            :class="{ online: serverOnline === true, offline: serverOnline === false }"
            role="status"
            aria-live="polite"
          >
            <span class="dot" aria-hidden="true"></span>
            <span class="server-text">{{ healthLabel }}</span>
          </span>
        </div>
      </div>
    </header>

    <main id="konten">
      <section class="wrap hero" aria-labelledby="judul">
        <div class="hero-main">
          <h1 id="judul">Pantau perubahan luka dari kunjungan ke kunjungan.</h1>
          <p class="hero-copy">
            Foto luka diproses untuk menandai area luka. Sistem lalu menunjukkan apakah luka
            mengecil atau membesar sejak kunjungan pertama.
          </p>
          <div class="hero-actions">
            <RouterLink class="btn" to="/pemeriksaan">
              Mulai pemeriksaan <span class="arrow" aria-hidden="true">→</span>
            </RouterLink>
            <a class="text-link" href="#alur">Pelajari alurnya</a>
          </div>
          <p class="hero-note">
            Alat bantu dokumentasi dan pemantauan visual. Hasilnya perlu ditinjau tenaga kesehatan
            dan bukan diagnosis.
          </p>
        </div>

        <div class="hero-preview">
          <div
            class="preview-card"
            role="group"
            aria-label="Contoh tampilan hasil: luka mengecil 30%"
          >
            <div v-if="previewVerdict.badge" class="preview-badge-row">
              <TrendBadge :tone="previewVerdict.badge.tone" :label="previewVerdict.badge.label" />
            </div>
            <p class="preview-sentence">{{ previewVerdict.sentence }}</p>
            <div v-if="previewVerdict.barsParams" class="preview-bars-wrap">
              <AreaComparisonBars
                :awal="previewVerdict.barsParams.awal"
                :sekarang="previewVerdict.barsParams.sekarang"
                :unit="previewVerdict.barsParams.unit"
                :trend-class="previewVerdict.trendClass"
              />
            </div>
          </div>
          <p class="preview-caption">Contoh tampilan, bukan data pasien</p>
        </div>
      </section>

      <section id="alur" class="section" aria-labelledby="t-alur">
        <div class="wrap pad">
          <h2 id="t-alur" class="section-title">Tiga langkah tiap kunjungan</h2>
          <div class="step-grid">
            <article class="step">
              <div class="step-num" aria-hidden="true">01</div>
              <h3>Pilih pasien</h3>
              <p>Pilih pasien terdaftar atau daftarkan pasien baru.</p>
            </article>
            <article class="step">
              <div class="step-num" aria-hidden="true">02</div>
              <h3>Foto luka</h3>
              <p>Ambil foto dengan kamera atau unggah dari galeri, lalu isi tanggal kunjungan.</p>
            </article>
            <article class="step">
              <div class="step-num" aria-hidden="true">03</div>
              <h3>Lihat hasil</h3>
              <p>Periksa area luka yang ditandai dan perubahannya sejak kunjungan pertama.</p>
            </article>
          </div>
        </div>
      </section>

      <section class="section band" aria-labelledby="t-foto">
        <div class="wrap pad">
          <div class="section-head">
            <h2 id="t-foto" class="section-title">Cara memotret luka</h2>
            <p class="section-intro">
              Ambil foto dengan jarak, sudut, dan cahaya yang sama di setiap kunjungan. Jarak yang
              berubah bisa membuat luka tampak lebih besar atau lebih kecil.
            </p>
          </div>
          <div class="guide-list">
            <article class="guide-item">
              <svg
                class="guide-ico"
                viewBox="0 0 34 34"
                fill="none"
                stroke="currentColor"
                stroke-width="1.5"
                aria-hidden="true"
              >
                <circle cx="17" cy="24" r="3" />
                <path d="M5 8h24M5 5v6M29 5v6" />
              </svg>
              <div class="guide-body">
                <div class="guide-num" aria-hidden="true">01</div>
                <h3>Jaga jarak tetap sama</h3>
                <p>
                  Pakai jarak yang sama tiap kunjungan, misalnya dengan tali atau penggaris
                  pengatur jarak. Jangan memakai zoom digital.
                </p>
              </div>
            </article>
            <article class="guide-item">
              <svg
                class="guide-ico"
                viewBox="0 0 34 34"
                fill="none"
                stroke="currentColor"
                stroke-width="1.5"
                aria-hidden="true"
              >
                <path d="M4 28h26" />
                <rect x="12" y="6" width="10" height="14" rx="2" />
                <path d="M17 20v8" />
              </svg>
              <div class="guide-body">
                <div class="guide-num" aria-hidden="true">02</div>
                <h3>Kamera tegak lurus</h3>
                <p>Arahkan kamera 90° ke permukaan luka dan letakkan luka di tengah bingkai.</p>
              </div>
            </article>
            <article class="guide-item">
              <svg
                class="guide-ico"
                viewBox="0 0 34 34"
                fill="none"
                stroke="currentColor"
                stroke-width="1.5"
                aria-hidden="true"
              >
                <circle cx="17" cy="17" r="5" />
                <path
                  d="M17 4v4M17 26v4M4 17h4M26 17h4M8 8l3 3M23 23l3 3M26 8l-3 3M11 23l-3 3"
                />
              </svg>
              <div class="guide-body">
                <div class="guide-num" aria-hidden="true">03</div>
                <h3>Cahaya merata</h3>
                <p>Hindari bayangan tajam dan pantulan cahaya.</p>
              </div>
            </article>
            <article class="guide-item">
              <svg
                class="guide-ico"
                viewBox="0 0 34 34"
                fill="none"
                stroke="currentColor"
                stroke-width="1.5"
                aria-hidden="true"
              >
                <rect x="5" y="7" width="24" height="20" rx="2" />
                <circle cx="14" cy="15" r="3" />
                <rect
                  x="17"
                  y="7"
                  width="12"
                  height="20"
                  fill="currentColor"
                  opacity=".12"
                  stroke="none"
                />
              </svg>
              <div class="guide-body">
                <div class="guide-num" aria-hidden="true">04</div>
                <h3>Tanpa filter</h3>
                <p>Pakai foto asli tanpa filter atau pengolahan.</p>
              </div>
            </article>
          </div>
          <p class="photo-retake">
            Ambil ulang bila foto buram, sudutnya terlalu miring, terlalu gelap atau silau, maupun
            saat luka tertutup perban, kain, atau cairan.
          </p>
        </div>
      </section>

      <section id="batasan" class="section" aria-labelledby="t-batasan">
        <div class="wrap pad">
          <h2 id="t-batasan" class="section-title">Batas sistem dan data pasien</h2>
          <div class="info-grid">
            <div class="info">
              <h3>Batasan sistem</h3>
              <p>
                Sistem menandai area luka pada foto dan menghitung luasnya sebagai persentase foto.
                Perubahan luka dibandingkan dengan kunjungan pertama.
              </p>
              <ul>
                <li>Bukan alat diagnosis dan tidak menilai jenis atau tingkat keparahan luka.</li>
                <li>
                  Tanpa penggaris, hasil berupa persentase foto, bukan ukuran fisik. Hasil dalam cm²
                  tersedia bila penggaris dikalibrasi pada foto.
                </li>
                <li>Hasil perlu ditinjau dan dikonfirmasi oleh tenaga kesehatan.</li>
              </ul>
            </div>
            <div class="info">
              <h3>Persetujuan dan data pasien</h3>
              <p>
                Persetujuan pasien (informed consent) harus diperoleh sebelum luka difoto. Jelaskan
                tujuan pemotretan dan penggunaan foto.
              </p>
              <p>
                Identitas dan foto pasien tersimpan di server lokal. Mulai kunjungan kedua, sistem
                mengirim angka hasil ukur dan status perubahan (bukan foto atau identitas) ke
                layanan Gemini milik Google untuk menyusun narasi. Bila layanan tidak tersedia,
                sistem memakai templat lokal.
              </p>
            </div>
          </div>
        </div>
      </section>

      <section class="wrap final-cta" aria-label="Mulai pemeriksaan">
        <RouterLink class="btn" to="/pemeriksaan">Mulai pemeriksaan</RouterLink>
      </section>
    </main>

    <footer class="site-footer">
      <div class="wrap footer-inner">
        <div class="footer-brand">WoundAI <span>· Pemantauan ulkus kusta</span></div>
      </div>
    </footer>
  </div>
</template>

<style scoped>
.h1-page {
  min-height: 100dvh;
  background: var(--bg);
  color: var(--text);
  font-family: var(--sans);
  font-size: var(--fs-md);
}

a {
  color: inherit;
  text-decoration: none;
}

.wrap {
  max-width: 1120px;
  width: 100%;
  margin: auto;
  padding: 0 24px;
}

h1,
h2,
h3,
p {
  margin: 0;
}

p,
li {
  text-wrap: pretty;
  overflow-wrap: break-word;
}

:focus-visible {
  outline: 2px solid var(--teal);
  outline-offset: 2px;
  border-radius: 3px;
}

.skip-link {
  position: absolute;
  left: 16px;
  top: -140px;
  z-index: 100;
  background: var(--navy);
  color: #fff;
  display: inline-flex;
  align-items: center;
  min-height: 44px;
  padding: 0 16px;
  max-width: calc(100% - 32px);
  font-size: 14px;
  font-weight: 600;
  border-radius: var(--radius);
  transition: top var(--dur);
}

.skip-link:focus {
  top: 10px;
}

/* Header menyamai H2-H5 */
.topbar {
  min-height: 64px;
  background: var(--surface);
  border-bottom: 1px solid var(--border);
}

.topbar-in {
  min-height: 64px;
  max-width: 1120px;
  margin: auto;
  padding: 0 24px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 44px;
  min-width: 0;
}

.brand-mark {
  width: 32px;
  height: 32px;
  border: 1.5px solid var(--navy);
  border-radius: 50%;
  display: grid;
  place-items: center;
  color: var(--navy);
  font-weight: 600;
  font-size: 18px;
  line-height: 1;
  flex: none;
}

.brand-name {
  display: block;
  font-size: 16px;
  font-weight: 650;
  color: var(--navy);
  letter-spacing: -0.01em;
  line-height: 1.2;
}

.brand-sub {
  display: block;
  font-size: 12px;
  color: var(--text-muted);
  line-height: 1.2;
}

.topright {
  display: flex;
  align-items: center;
  gap: 20px;
  min-width: 0;
}

.topnav {
  display: flex;
  height: 64px;
  gap: 4px;
}

.topnav a {
  display: flex;
  align-items: center;
  min-height: 44px;
  padding: 0 12px;
  font-size: 14px;
  color: var(--text-2);
  position: relative;
  transition: color var(--dur);
}

.topnav a:hover {
  color: var(--navy);
}

.topnav a[aria-current='page'] {
  color: var(--navy);
  font-weight: 650;
}

.topnav a[aria-current='page']::after {
  content: '';
  position: absolute;
  left: 12px;
  right: 12px;
  bottom: -1px;
  height: 2px;
  background: var(--teal);
}

.server-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  font-weight: 400;
  color: var(--text-muted);
  white-space: nowrap;
}

.server-pill .dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #94a3b8;
  flex: none;
}

.server-pill.online .dot {
  background: #16a34a;
}

.server-pill.offline .dot {
  background: #dc2626;
}

/* Hero */
.hero {
  padding-top: 40px;
  padding-bottom: 44px;
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) minmax(0, 0.85fr);
  gap: 36px;
  align-items: center;
}

.hero > * {
  min-width: 0;
}

h1 {
  font-size: clamp(28px, 3vw, 36px);
  line-height: 1.18;
  letter-spacing: -0.025em;
  font-weight: 650;
  color: var(--navy);
  margin: 0 0 14px;
  max-width: 520px;
}

.hero-copy {
  font-size: var(--fs-lg);
  line-height: 1.65;
  color: var(--text-2);
  max-width: 500px;
}

.hero-actions {
  display: flex;
  align-items: center;
  gap: 20px;
  margin-top: 22px;
  flex-wrap: wrap;
}

.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  min-height: 44px;
  padding: 8px 20px;
  max-width: 100%;
  background: var(--navy);
  color: #fff;
  font-size: 14px;
  font-weight: 600;
  border-radius: var(--radius);
  border: 0;
  cursor: pointer;
  font-family: inherit;
  text-align: center;
  transition: background-color var(--dur) ease;
}

.btn:hover {
  background: var(--navy-hover);
}

.btn:hover .arrow {
  transform: translateX(3px);
}

.arrow {
  display: inline-block;
  transition: transform var(--dur);
}

.text-link {
  display: inline-flex;
  align-items: center;
  min-height: 44px;
  padding: 0 2px;
  font-size: 14px;
  font-weight: 600;
  color: var(--teal);
  text-decoration: underline;
  text-underline-offset: 4px;
  text-decoration-thickness: 1.5px;
  transition: color var(--dur);
}

.text-link:hover {
  color: var(--navy);
}

.hero-note {
  margin-top: 18px;
  padding-top: 12px;
  border-top: 1px solid var(--border);
  max-width: 470px;
  color: var(--text-muted);
  font-size: var(--fs-sm);
  line-height: 1.55;
}

.hero-preview {
  min-width: 0;
  width: 100%;
}

.preview-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  padding: 20px 22px;
  min-width: 0;
}

.preview-badge-row {
  margin-bottom: 10px;
}

.preview-sentence {
  font-size: 15.5px;
  font-weight: 650;
  color: var(--navy);
  line-height: 1.4;
}

.preview-bars-wrap {
  width: 100%;
  max-width: 560px;
  min-width: 0;
  overflow-x: auto;
}

.preview-caption {
  margin-top: 8px;
  font-size: 12.5px;
  color: var(--text-muted);
}

/* Sections */
.section {
  border-top: 1px solid var(--border);
}

.band {
  background: var(--band);
}

.pad {
  padding-top: 40px;
  padding-bottom: 44px;
}

.section-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  gap: 24px;
  margin-bottom: 22px;
}

.section-title {
  font-size: 22px;
  line-height: 1.25;
  letter-spacing: -0.02em;
  font-weight: 650;
  color: var(--navy);
  margin-bottom: 20px;
}

.section-head .section-title {
  margin-bottom: 0;
}

.section-intro {
  max-width: 480px;
  color: var(--text-2);
  font-size: var(--fs-md);
  line-height: 1.6;
}

/* Step Grid */
.step-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  background: var(--surface);
  border-radius: var(--radius-lg);
  border: 1px solid var(--border);
}

.step {
  padding: 20px 22px 22px;
  min-width: 0;
}

.step + .step {
  border-left: 1px solid var(--border);
}

.step-num {
  font-family: var(--mono);
  font-size: 18px;
  font-weight: 700;
  color: var(--teal);
  line-height: 1.2;
}

.step h3 {
  font-size: 16.5px;
  letter-spacing: -0.015em;
  color: var(--navy);
  margin: 8px 0 6px;
  font-weight: 650;
}

.step p {
  font-size: var(--fs-sm);
  line-height: 1.6;
  color: var(--text-2);
}

/* Guide List */
.guide-list {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  border-top: 1px solid var(--border-strong);
}

.guide-item {
  padding: 18px 18px 0 0;
  min-width: 0;
}

.guide-item + .guide-item {
  border-left: 1px solid var(--border);
  padding-left: 18px;
}

.guide-ico {
  width: 32px;
  height: 32px;
  margin-bottom: 10px;
  color: var(--teal);
  display: block;
}

.guide-num {
  font-family: var(--mono);
  font-size: 12px;
  color: var(--teal);
  font-weight: 700;
}

.guide-item h3 {
  font-size: var(--fs-md);
  font-weight: 650;
  color: var(--navy);
  margin: 6px 0 4px;
  line-height: 1.35;
}

.guide-item p {
  font-size: var(--fs-sm);
  line-height: 1.55;
  color: var(--text-2);
}

.photo-retake {
  margin-top: 20px;
  padding: 12px 16px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  font-size: 14px;
  line-height: 1.55;
  color: var(--text-2);
}

/* Info Grid */
.info-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 20px;
}

.info {
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  background: var(--surface);
  padding: 20px 22px 22px;
  min-width: 0;
}

.info h3 {
  font-size: 17px;
  letter-spacing: -0.015em;
  font-weight: 650;
  color: var(--navy);
  margin-bottom: 10px;
}

.info p,
.info li {
  font-size: var(--fs-sm);
  line-height: 1.6;
  color: var(--text-2);
}

.info p + p {
  margin-top: 10px;
}

.info ul {
  margin: 10px 0 0;
  padding-left: 18px;
  display: grid;
  gap: 6px;
}

/* Final CTA & Footer */
.final-cta {
  border-top: 1px solid var(--border);
  padding-top: 28px;
  padding-bottom: 32px;
  display: flex;
  justify-content: center;
}

.site-footer {
  border-top: 1px solid var(--border);
  background: var(--surface);
  padding: 16px 0 20px;
}

.footer-brand {
  font-size: var(--fs-sm);
  font-weight: 650;
  color: var(--navy);
}

.footer-brand span {
  font-weight: 400;
  color: var(--text-muted);
}

/* Responsive */
@media (max-width: 1000px) {
  .hero {
    grid-template-columns: minmax(0, 1fr);
    gap: 22px;
    padding-top: 28px;
    padding-bottom: 32px;
  }
  .guide-list {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    row-gap: 20px;
  }
  .guide-item:nth-child(3) {
    border-left: 0;
    padding-left: 0;
  }
  .section-head {
    flex-direction: column;
    align-items: flex-start;
    gap: 8px;
  }
}

@media (max-width: 760px) {
  .wrap {
    padding: 0 16px;
  }
  .topbar-in {
    padding: 8px 16px;
    gap: 4px;
  }
  .topright {
    width: 100%;
    justify-content: space-between;
    gap: 8px;
    flex-wrap: wrap;
  }
  .topnav {
    height: auto;
    min-height: 44px;
  }
  .topnav a {
    padding: 0 10px;
    min-height: 44px;
  }
  .topnav a[aria-current='page']::after {
    left: 10px;
    right: 10px;
    bottom: 0;
  }
  .brand-sub {
    display: none;
  }
  .server-pill {
    font-size: 12px;
  }
  .hero {
    padding-top: 18px;
    padding-bottom: 22px;
    gap: 16px;
  }
  h1 {
    font-size: 28px;
    margin-bottom: 10px;
  }
  .hero-copy {
    font-size: var(--fs-md);
    line-height: 1.55;
  }
  .hero-actions {
    margin-top: 16px;
    gap: 14px;
  }
  .hero-note {
    margin-top: 14px;
    padding-top: 10px;
  }
  .preview-card {
    padding: 14px 16px;
  }
  .pad {
    padding-top: 22px;
    padding-bottom: 24px;
  }
  .section-title {
    font-size: 20px;
    margin-bottom: 12px;
  }
  .section-head {
    margin-bottom: 12px;
  }
  .step-grid,
  .info-grid,
  .guide-list {
    grid-template-columns: minmax(0, 1fr);
    row-gap: 0;
  }
  .step {
    padding: 12px 14px;
  }
  .step + .step {
    border-left: 0;
    border-top: 1px solid var(--border);
  }
  .step h3 {
    margin: 4px 0 3px;
  }
  .guide-item {
    display: grid;
    grid-template-columns: 28px minmax(0, 1fr);
    gap: 12px;
    align-items: start;
    padding: 12px 0;
  }
  .guide-item + .guide-item {
    border-left: 0;
    padding-left: 0;
    border-top: 1px solid var(--border);
  }
  .guide-ico {
    width: 28px;
    height: 28px;
    margin-bottom: 0;
  }
  .guide-item h3 {
    margin: 2px 0;
  }
  .photo-retake {
    margin-top: 12px;
    padding: 12px 14px;
  }
  .info {
    padding: 14px 16px;
  }
  .info-grid {
    gap: 12px;
  }
  .final-cta {
    padding-top: 20px;
    padding-bottom: 24px;
  }
  .final-cta .btn {
    width: 100%;
  }
}

@media (prefers-reduced-motion: reduce) {
  .skip-link,
  .topnav a,
  .btn,
  .arrow,
  .text-link {
    transition: none;
  }
}
</style>
