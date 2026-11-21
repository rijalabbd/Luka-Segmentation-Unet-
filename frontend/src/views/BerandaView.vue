<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { checkServerHealth } from '@/api/patients'
import HeroFlow from '@/components/HeroFlow.vue'

const rootEl = ref<HTMLElement | null>(null)
const serverOnline = ref<boolean | null>(null)
const healthLabel = ref('Memeriksa server...')

let unmounted = false
let mm: { revert: () => void } | null = null
let lenisInstance: {
  scrollTo: (target: string, opts?: { duration?: number }) => void
  destroy: () => void
} | null = null

function prefersReducedMotion(): boolean {
  return (
    typeof window !== 'undefined' &&
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches
  )
}

function onScrollToAlur(e: Event) {
  if (!lenisInstance) return
  e.preventDefault()
  lenisInstance.scrollTo('#alur', { duration: 0.85 })
}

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

  if (
    typeof window === 'undefined' ||
    (typeof navigator !== 'undefined' && /jsdom/i.test(navigator.userAgent)) ||
    prefersReducedMotion()
  ) {
    return
  }

  void (async () => {
    const [{ default: gsap }, { ScrollTrigger }, { default: Lenis }] = await Promise.all([
      import('gsap'),
      import('gsap/ScrollTrigger'),
      import('lenis'),
    ])
    if (unmounted || !rootEl.value) return

    gsap.registerPlugin(ScrollTrigger)
    const matchMedia = gsap.matchMedia()
    mm = matchMedia

    matchMedia.add(
      '(prefers-reduced-motion: no-preference)',
      () => {
        gsap.from('.h1-line-inner', {
          yPercent: 108,
          opacity: 0,
          duration: 0.78,
          stagger: 0.1,
          ease: 'power4.out',
          clearProps: 'transform,opacity',
        })

        gsap.from(['.hero-copy', '.hero-actions', '.hero-note', '.hero-preview'], {
          y: 18,
          opacity: 0,
          duration: 0.62,
          stagger: 0.08,
          delay: 0.16,
          ease: 'power3.out',
          clearProps: 'transform,opacity',
        })

        const connector = rootEl.value?.querySelector('.step-connector-line')
        if (connector) {
          gsap.fromTo(
            connector,
            { strokeDashoffset: 100 },
            {
              strokeDashoffset: 0,
              duration: 0.85,
              ease: 'power2.out',
              scrollTrigger: {
                trigger: '#alur',
                start: 'top 96%',
                once: true,
              },
            },
          )
        }

        gsap.from('#alur .step', {
          y: 14,
          opacity: 0,
          duration: 0.55,
          stagger: 0.1,
          ease: 'power3.out',
          clearProps: 'transform,opacity',
          scrollTrigger: {
            trigger: '#alur .step-grid',
            start: 'top 96%',
            once: true,
          },
        })

        gsap.from('.guide-item', {
          y: 18,
          opacity: 0,
          duration: 0.55,
          stagger: 0.09,
          ease: 'power3.out',
          clearProps: 'transform,opacity',
          scrollTrigger: {
            trigger: '.guide-list',
            start: 'top 86%',
            once: true,
            onEnter: () => {
              rootEl.value?.querySelector('.guide-list')?.classList.add('is-settled')
            },
          },
        })

        gsap.from('.photo-retake', {
          y: 14,
          opacity: 0,
          duration: 0.5,
          ease: 'power3.out',
          clearProps: 'transform,opacity',
          scrollTrigger: {
            trigger: '.photo-retake',
            start: 'top 90%',
            once: true,
          },
        })

        gsap.from('#batasan .info', {
          y: 20,
          opacity: 0,
          duration: 0.58,
          stagger: 0.12,
          ease: 'power3.out',
          clearProps: 'transform,opacity',
          scrollTrigger: {
            trigger: '#batasan .info-grid',
            start: 'top 86%',
            once: true,
          },
        })

        gsap.from('.closing-in', {
          y: 16,
          opacity: 0,
          duration: 0.55,
          ease: 'power3.out',
          clearProps: 'transform,opacity',
          scrollTrigger: {
            trigger: '.closing-band',
            start: 'top 90%',
            once: true,
          },
        })
      },
      rootEl.value,
    )

    matchMedia.add(
      '(min-width: 900px) and (pointer: fine) and (prefers-reduced-motion: no-preference)',
      () => {
        const lenis = new Lenis({
          duration: 1.05,
          smoothWheel: true,
          autoRaf: false,
        })
        lenisInstance = lenis
        document.documentElement.style.scrollBehavior = 'auto'

        lenis.on('scroll', ScrollTrigger.update)
        const onTick = (time: number) => {
          lenis.raf(time * 1000)
        }
        gsap.ticker.add(onTick)
        gsap.ticker.lagSmoothing(0)

        gsap.to('.hero-preview', {
          y: -14,
          ease: 'none',
          scrollTrigger: {
            trigger: '.hero',
            start: 'top top',
            end: 'bottom top',
            scrub: true,
          },
        })

        return () => {
          gsap.ticker.remove(onTick)
          lenis.destroy()
          lenisInstance = null
          document.documentElement.style.scrollBehavior = ''
        }
      },
      rootEl.value,
    )
  })()
})

onBeforeUnmount(() => {
  unmounted = true
  mm?.revert()
  mm = null
  lenisInstance?.destroy()
  lenisInstance = null
  if (typeof document !== 'undefined') {
    document.documentElement.style.scrollBehavior = ''
  }
})
</script>

<template>
  <div ref="rootEl" class="h1-page">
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
          <h1 id="judul">
            <span class="h1-line"><span class="h1-line-inner">Pantau perubahan luka</span></span>{{ ' ' }}<span class="h1-line"><span class="h1-line-inner">dari kunjungan ke kunjungan.</span></span>
          </h1>
          <p class="hero-copy">
            Foto luka diproses untuk menandai area luka. Sistem lalu menunjukkan apakah luka
            mengecil atau membesar sejak kunjungan pertama.
          </p>
          <div class="hero-actions">
            <RouterLink class="btn" to="/pemeriksaan">
              Mulai pemeriksaan <span class="arrow" aria-hidden="true">→</span>
            </RouterLink>
            <a class="text-link" href="#alur" @click="onScrollToAlur">Pelajari alurnya</a>
          </div>
          <p class="hero-note">
            Alat bantu dokumentasi dan pemantauan visual. Hasilnya perlu ditinjau tenaga kesehatan
            dan bukan diagnosis.
          </p>
        </div>

        <div class="hero-preview">
          <HeroFlow />
        </div>
      </section>

      <section id="alur" class="section band" aria-labelledby="t-alur">
        <div class="wrap pad">
          <div class="section-head">
            <h2 id="t-alur" class="section-title">Tiga langkah tiap kunjungan</h2>
            <p class="section-intro">
              Alur ringkas agar tenaga kesehatan dapat berfokus pada dokumentasi dan peninjauan
              hasil.
            </p>
          </div>

          <svg class="step-connector" viewBox="0 0 800 16" aria-hidden="true">
            <line x1="20" y1="8" x2="780" y2="8" stroke="#dce4ec" stroke-width="1.5" />
            <line
              class="step-connector-line"
              x1="20"
              y1="8"
              x2="780"
              y2="8"
              stroke="#1f6368"
              stroke-width="1.5"
              pathLength="100"
            />
            <circle cx="20" cy="8" r="3.5" fill="#1f6368" />
            <circle cx="400" cy="8" r="3.5" fill="#1f6368" />
            <circle cx="780" cy="8" r="3.5" fill="#1f6368" />
          </svg>

          <div class="step-grid">
            <article class="step">
              <div class="step-num" aria-hidden="true">01</div>
              <h3>Pilih pasien</h3>
              <p>Pilih pasien terdaftar atau daftarkan pasien baru sebelum memulai pemeriksaan.</p>
            </article>
            <article class="step">
              <div class="step-num" aria-hidden="true">02</div>
              <h3>Foto luka</h3>
              <p>
                Ambil foto langsung dengan kamera terpandu bayangan awal atau unggah dari galeri,
                lalu isi tanggal kunjungan.
              </p>
            </article>
            <article class="step">
              <div class="step-num" aria-hidden="true">03</div>
              <h3>Lihat hasil</h3>
              <p>
                Periksa area luka yang ditandai, bandingkan perubahannya sejak kunjungan pertama,
                dan tinjau ringkasannya.
              </p>
            </article>
          </div>
        </div>
      </section>

      <section class="section" aria-labelledby="t-foto">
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
                <g class="g-dist"><path d="M5 8h24M5 5v6M29 5v6" /></g>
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
                <g class="g-angle">
                  <rect x="12" y="6" width="10" height="14" rx="2" />
                  <path d="M17 20v8" />
                </g>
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
                <g class="g-light">
                  <circle cx="17" cy="17" r="5" />
                  <path
                    d="M17 4v4M17 26v4M4 17h4M26 17h4M8 8l3 3M23 23l3 3M26 8l-3 3M11 23l-3 3"
                  />
                </g>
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
                  class="g-filter"
                  x="17"
                  y="7"
                  width="12"
                  height="20"
                  fill="currentColor"
                  opacity=".18"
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

      <section id="batasan" class="section band" aria-labelledby="t-batasan">
        <div class="wrap pad">
          <h2 id="t-batasan" class="section-title">Batas sistem dan data pasien</h2>
          <div class="info-grid">
            <div class="info">
              <div class="info-head">
                <svg class="info-ico" width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true">
                  <rect x="4" y="3" width="12" height="14" rx="2" />
                  <path d="M7 7.5h6M7 10.5h6M7 13.5h4" stroke-linecap="round" />
                </svg>
                <h3>Batasan sistem</h3>
              </div>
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
              <div class="info-head">
                <svg class="info-ico" width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true">
                  <path d="M10 2.5 16 5v4.5c0 4-2.5 6.8-6 8-3.5-1.2-6-4-6-8V5l6-2.5Z" />
                  <path d="M7.8 10.2 9.4 11.8 12.6 8.6" stroke-linecap="round" stroke-linejoin="round" />
                </svg>
                <h3>Persetujuan dan data pasien</h3>
              </div>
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
              <div class="privacy-strip">
                <span>Server lokal (foto &amp; identitas)</span>
                <span aria-hidden="true">→</span>
                <span>Hanya angka</span>
                <span aria-hidden="true">→</span>
                <span>Gemini / templat lokal</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section class="closing-band" aria-labelledby="t-closing">
        <div class="wrap closing-in">
          <div class="closing-copy">
            <h2 id="t-closing">Siap mendokumentasikan pemeriksaan luka?</h2>
            <p>Pilih pasien untuk memulai kunjungan baru atau membuka riwayat pemantauan.</p>
          </div>
          <RouterLink class="btn btn-light" to="/pemeriksaan">Mulai pemeriksaan</RouterLink>
        </div>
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

.h1-page ::selection {
  background: var(--teal-soft);
  color: var(--navy);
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
  padding-top: 44px;
  padding-bottom: 48px;
  display: grid;
  grid-template-columns: minmax(0, 1.05fr) minmax(0, 0.95fr);
  gap: 40px;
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
  margin: 0 0 16px;
  max-width: 520px;
}

.h1-line {
  display: block;
  overflow: hidden;
  padding-bottom: 0.08em;
  margin-bottom: -0.08em;
}

.h1-line-inner {
  display: block;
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
  margin-top: 24px;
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
  transition:
    background-color var(--dur) ease,
    transform var(--dur) cubic-bezier(0.16, 1, 0.3, 1),
    box-shadow var(--dur) ease;
}

.btn:hover {
  background: var(--navy-hover);
  transform: translateY(-1px);
  box-shadow: 0 6px 18px rgba(15, 41, 66, 0.14);
}

.btn:active {
  transform: scale(0.98);
  box-shadow: none;
}

.btn:hover .arrow {
  transform: translateX(4px);
}

.arrow {
  display: inline-block;
  transition: transform var(--dur) cubic-bezier(0.16, 1, 0.3, 1);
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
  margin-top: 22px;
  padding-top: 14px;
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

/* Sections */
.section {
  border-top: 1px solid var(--border);
}

.band {
  background: var(--band);
}

.pad {
  padding-top: 44px;
  padding-bottom: 48px;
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

/* Step Connector & Step Grid */
.step-connector {
  display: block;
  width: 100%;
  height: 16px;
  margin-bottom: 12px;
}

.step-connector-line {
  stroke-dasharray: 100;
  stroke-dashoffset: 0;
}

.step-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  background: var(--surface);
  border-radius: var(--radius-lg);
  border: 1px solid var(--border);
}

.step {
  padding: 22px 24px;
  min-width: 0;
}

.step + .step {
  border-left: 1px solid var(--border);
}

.step-num {
  font-family: var(--mono);
  font-variant-numeric: tabular-nums;
  font-size: 18px;
  font-weight: 700;
  color: var(--teal);
  line-height: 1.2;
}

.step h3 {
  font-size: 16.5px;
  letter-spacing: -0.015em;
  color: var(--navy);
  margin: 10px 0 6px;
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
  padding: 20px 18px 0 0;
  min-width: 0;
}

.guide-item + .guide-item {
  border-left: 1px solid var(--border);
  padding-left: 18px;
}

.guide-ico {
  width: 34px;
  height: 34px;
  margin-bottom: 10px;
  color: var(--teal);
  display: block;
}

.guide-ico .g-dist,
.guide-ico .g-angle,
.guide-ico .g-light,
.guide-ico .g-filter {
  transform-box: fill-box;
  transform-origin: center;
  transition:
    transform 460ms cubic-bezier(0.16, 1, 0.3, 1),
    opacity 400ms ease;
}

.guide-ico .g-angle {
  transform: rotate(-16deg);
}

.guide-list.is-settled .g-angle,
.guide-item:hover .g-angle {
  transform: rotate(0deg);
}

.guide-list.is-settled .g-filter,
.guide-item:hover .g-filter {
  transform: translateX(7px);
  opacity: 0.08;
}

.guide-item:hover .g-dist {
  transform: scaleX(1.12);
}

.guide-item:hover .g-light {
  transform: scale(1.12);
}

.guide-num {
  font-family: var(--mono);
  font-variant-numeric: tabular-nums;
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
  margin-top: 22px;
  padding: 13px 16px;
  background: var(--band);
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
  padding: 22px 24px;
  min-width: 0;
}

.info-head {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
}

.info-ico {
  color: var(--teal);
  flex: none;
}

.info h3 {
  font-size: 17px;
  letter-spacing: -0.015em;
  font-weight: 650;
  color: var(--navy);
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

.privacy-strip {
  margin-top: 14px;
  padding: 10px 12px;
  background: var(--bg);
  border-radius: var(--radius);
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 10px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--navy);
}

.privacy-strip span[aria-hidden='true'] {
  color: var(--teal);
}

/* Closing Navy Band & Footer */
.closing-band {
  background: var(--navy);
  color: #ffffff;
  padding: 36px 0;
}

.closing-in {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  flex-wrap: wrap;
}

.closing-copy {
  min-width: 0;
  max-width: 560px;
}

.closing-copy h2 {
  font-size: 22px;
  font-weight: 650;
  color: #ffffff;
  letter-spacing: -0.02em;
  margin-bottom: 6px;
}

.closing-copy p {
  font-size: var(--fs-md);
  color: #dbe7f3;
  line-height: 1.55;
}

.btn-light {
  background: #ffffff;
  color: var(--navy);
  flex: none;
}

.btn-light:hover {
  background: var(--teal-soft);
  color: var(--navy);
  box-shadow: 0 6px 18px rgba(0, 0, 0, 0.2);
}

.btn-light:focus-visible {
  outline: 2px solid #ffffff;
  outline-offset: 2px;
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
    gap: 24px;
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
    padding-bottom: 24px;
    gap: 18px;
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
  .pad {
    padding-top: 24px;
    padding-bottom: 28px;
  }
  .section-title {
    font-size: 20px;
    margin-bottom: 12px;
  }
  .section-head {
    margin-bottom: 14px;
  }
  .step-connector {
    display: none;
  }
  .step-grid,
  .info-grid,
  .guide-list {
    grid-template-columns: minmax(0, 1fr);
    row-gap: 0;
  }
  .step {
    padding: 14px;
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
    grid-template-columns: 32px minmax(0, 1fr);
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
    width: 32px;
    height: 32px;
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
    padding: 16px;
  }
  .info-grid {
    gap: 12px;
  }
  .closing-band {
    padding: 28px 0;
  }
  .closing-copy h2 {
    font-size: 20px;
  }
  .btn-light {
    width: 100%;
  }
}

@media (prefers-reduced-motion: reduce) {
  .guide-ico .g-dist,
  .guide-ico .g-angle,
  .guide-ico .g-light,
  .guide-ico .g-filter {
    transition: none;
    transform: none;
  }
  .skip-link,
  .topnav a,
  .btn,
  .arrow,
  .text-link {
    transition: none;
  }
}
</style>
