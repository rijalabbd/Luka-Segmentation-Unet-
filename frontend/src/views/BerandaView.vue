<script setup lang="ts">
import '@fontsource/poppins/400.css'
import '@fontsource/poppins/500.css'
import '@fontsource/poppins/600.css'
import '@fontsource/poppins/700.css'
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import HeroFlow from '@/components/HeroFlow.vue'
import WarmAmbientBg from '@/components/WarmAmbientBg.vue'

const rootEl = ref<HTMLElement | null>(null)
const heroSlideIdx = ref(0)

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

function onHeroStepChange(idx: number) {
  heroSlideIdx.value = idx
}

function onScrollToAlur(e: Event) {
  if (!lenisInstance) return
  e.preventDefault()
  lenisInstance.scrollTo('#alur', { duration: 0.85 })
}

onMounted(() => {
  document.title = 'Beranda · WoundAI'

  if (
    typeof window === 'undefined' ||
    (typeof navigator !== 'undefined' && /jsdom/i.test(navigator.userAgent)) ||
    prefersReducedMotion() ||
    (typeof window.matchMedia === 'function' &&
      window.matchMedia('(max-width: 767px), (pointer: coarse)').matches)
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

        gsap.from(['.hero-copy', '.hero-actions', '.hero-stage-wrap', '.hero-note'], {
          y: 16,
          opacity: 0,
          duration: 0.62,
          stagger: 0.08,
          delay: 0.14,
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
            start: 'top 88%',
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
            start: 'top 92%',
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
            start: 'top 88%',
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

    <main id="konten">
      <!-- Hero Terpusat + Komposisi Garis Halus & Hangat -->
      <section class="hero-section" aria-labelledby="judul">
        <WarmAmbientBg variant="hero" />
        <div class="hero-telemetry-bg" aria-hidden="true">
          <span class="depth-layer hero-telemetry-depth">
            <svg
              class="hero-telemetry-svg"
              viewBox="0 0 1440 620"
              preserveAspectRatio="xMidYMid slice"
              fill="none"
            >
              <defs>
                <linearGradient id="h1-track-grad-a" x1="0%" y1="80%" x2="100%" y2="20%">
                  <stop offset="0%" stop-color="#c2b8a8" stop-opacity="0" />
                  <stop offset="28%" stop-color="#c7d6cf" stop-opacity="0.34" />
                  <stop offset="72%" stop-color="#d8cfc1" stop-opacity="0.32" />
                  <stop offset="100%" stop-color="#c2b8a8" stop-opacity="0" />
                </linearGradient>
                <linearGradient id="h1-track-grad-b" x1="0%" y1="90%" x2="100%" y2="10%">
                  <stop offset="0%" stop-color="#e7dfd2" stop-opacity="0" />
                  <stop offset="35%" stop-color="#dfc3ae" stop-opacity="0.28" />
                  <stop offset="70%" stop-color="#c7d6cf" stop-opacity="0.28" />
                  <stop offset="100%" stop-color="#e7dfd2" stop-opacity="0" />
                </linearGradient>
              </defs>
              <path
                class="hero-track-line"
                d="M -60 530 C 260 510, 440 250, 780 310 C 1060 360, 1210 170, 1500 130"
                pathLength="100"
                stroke="url(#h1-track-grad-a)"
                stroke-width="1.3"
              />
              <path
                class="hero-track-line"
                d="M -40 575 C 310 540, 510 290, 830 345 C 1110 392, 1245 215, 1510 175"
                pathLength="100"
                stroke="url(#h1-track-grad-b)"
                stroke-width="1.4"
              />
              <path
                class="hero-track-line"
                d="M 40 610 C 370 555, 575 335, 890 375 C 1140 406, 1280 265, 1520 230"
                pathLength="100"
                stroke="url(#h1-track-grad-a)"
                stroke-width="1"
                stroke-dasharray="3 7"
              />
              <path
                class="hero-track-pulse"
                d="M -60 530 C 260 510, 440 250, 780 310 C 1060 360, 1210 170, 1500 130"
                pathLength="100"
                stroke="#2e5e54"
                stroke-opacity="0.28"
                stroke-width="1.6"
                stroke-linecap="round"
              />
              <path
                class="hero-track-pulse is-delayed"
                d="M -40 575 C 310 540, 510 290, 830 345 C 1110 392, 1245 215, 1510 175"
                pathLength="100"
                stroke="#c27d52"
                stroke-opacity="0.32"
                stroke-width="1.6"
                stroke-linecap="round"
              />
              <g class="hero-track-node" transform="translate(268 424)">
                <circle r="9" stroke="#2e5e54" stroke-opacity="0.14" stroke-width="1" />
                <circle r="3" fill="#2e5e54" fill-opacity="0.2" />
              </g>
              <g class="hero-track-node is-alt" transform="translate(1168 238)">
                <circle r="11" stroke="#c27d52" stroke-opacity="0.16" stroke-width="1" stroke-dasharray="3 3" />
                <circle r="3" fill="#c27d52" fill-opacity="0.24" />
              </g>
            </svg>
          </span>
        </div>

        <div class="wrap hero">
          <div class="hero-head">
            <h1 id="judul">
              <span class="h1-line"><span class="h1-line-inner">Pantau <span class="h1-accent">perubahan luka</span></span></span>{{ ' ' }}<span class="h1-line"><span class="h1-line-inner">dari kunjungan ke kunjungan.</span></span>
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
          </div>

          <div class="hero-stage-wrap" :class="`is-slide-${heroSlideIdx}`">
            <div class="hero-orb hero-orb-mint" aria-hidden="true">
              <span class="slide-layer">
                <span class="depth-layer">
                  <span class="hero-orb-shape hero-orb-shape-mint">
                    <svg class="h1-gel-cell-svg" viewBox="0 0 260 260" fill="none">
                      <defs>
                        <radialGradient id="h1-gel-grad" cx="40%" cy="40%" r="65%">
                          <stop offset="0%" stop-color="#e7dfd2" stop-opacity="0.52" />
                          <stop offset="68%" stop-color="#d8cfc1" stop-opacity="0.34" />
                          <stop offset="100%" stop-color="#c7d6cf" stop-opacity="0.14" />
                        </radialGradient>
                        <radialGradient id="h1-gel-core-grad" cx="50%" cy="50%" r="50%">
                          <stop offset="0%" stop-color="#c7d6cf" stop-opacity="0.24" />
                          <stop offset="100%" stop-color="#e7dfd2" stop-opacity="0" />
                        </radialGradient>
                      </defs>
                      <circle class="h1-gel-core" cx="128" cy="132" r="76" fill="url(#h1-gel-core-grad)" />
                      <path
                        class="h1-gel-body"
                        d="M126 24c25-4 54 6 66 29 11 21 6 39 21 57 16 19 26 46 11 71-14 24-46 31-71 26-22-4-37-18-59-14-24 4-49-6-61-28-12-23 0-51 15-71 14-18 14-39 31-54 14-13 28-13 47-16Z"
                        fill="url(#h1-gel-grad)"
                        stroke="rgba(216, 207, 193, 0.55)"
                        stroke-width="1.2"
                      />
                      <g class="h1-gel-sat">
                        <circle
                          cx="212"
                          cy="58"
                          r="16"
                          fill="#e7dfd2"
                          fill-opacity="0.4"
                          stroke="rgba(216, 207, 193, 0.5)"
                          stroke-width="1"
                        />
                      </g>
                    </svg>
                  </span>
                </span>
              </span>
            </div>
            <div class="hero-orb hero-orb-lime" aria-hidden="true">
              <span class="slide-layer">
                <span class="depth-layer">
                  <span class="hero-orb-shape hero-orb-shape-lime">
                    <svg class="h1-lens-cluster-svg" viewBox="0 0 250 250" fill="none">
                      <defs>
                        <radialGradient id="h1-lime-lens-grad" cx="42%" cy="42%" r="64%">
                          <stop offset="0%" stop-color="#efe5d8" stop-opacity="0.54" />
                          <stop offset="68%" stop-color="#dfc3ae" stop-opacity="0.26" />
                          <stop offset="100%" stop-color="#e7dfd2" stop-opacity="0.1" />
                        </radialGradient>
                        <radialGradient id="h1-sub-lens-grad" cx="40%" cy="40%" r="65%">
                          <stop offset="0%" stop-color="#e7dfd2" stop-opacity="0.48" />
                          <stop offset="100%" stop-color="#c7d6cf" stop-opacity="0.16" />
                        </radialGradient>
                      </defs>
                      <circle
                        class="h1-main-lens"
                        cx="126"
                        cy="132"
                        r="78"
                        fill="url(#h1-lime-lens-grad)"
                        stroke="rgba(216, 207, 193, 0.52)"
                        stroke-width="1.2"
                      />
                      <g class="h1-sub-lens">
                        <circle
                          cx="62"
                          cy="74"
                          r="36"
                          fill="url(#h1-sub-lens-grad)"
                          stroke="rgba(216, 207, 193, 0.48)"
                          stroke-width="1"
                        />
                      </g>
                    </svg>
                  </span>
                </span>
              </span>
            </div>
            <div class="hero-shape hero-shape-pill" aria-hidden="true">
              <span class="slide-layer">
                <span class="depth-layer">
                  <span class="hero-shape-inner hero-capsule">
                    <svg class="h1-capsule-svg" viewBox="0 0 210 84" fill="none">
                      <circle cx="168" cy="42" r="14" stroke="rgba(46, 94, 84, 0.22)" stroke-width="1.2" stroke-dasharray="3 4" />
                      <circle cx="168" cy="42" r="3.5" fill="#2e5e54" fill-opacity="0.28" />
                    </svg>
                  </span>
                </span>
              </span>
            </div>
            <div class="hero-shape hero-shape-plus" aria-hidden="true">
              <span class="slide-layer">
                <span class="depth-layer">
                  <svg
                    class="hero-shape-inner hero-plus-svg"
                    viewBox="0 0 96 96"
                    fill="none"
                  >
                    <circle
                      class="h1-reticle-ring"
                      cx="48"
                      cy="48"
                      r="40"
                      stroke="rgba(46, 94, 84, 0.16)"
                      stroke-width="1.2"
                      stroke-dasharray="5 7"
                    />
                    <path
                      d="M41 20a7 7 0 0 1 14 0v14h14a7 7 0 0 1 0 14H55v14a7 7 0 0 1-14 0V48H27a7 7 0 0 1 0-14h14V20Z"
                      fill="#e7dfd2"
                      fill-opacity="0.48"
                      stroke="#d8cfc1"
                      stroke-width="1.2"
                    />
                  </svg>
                </span>
              </span>
            </div>
            <div class="hero-shape hero-shape-arc" aria-hidden="true">
              <span class="slide-layer">
                <span class="depth-layer">
                  <svg class="hero-shape-inner hero-orbit-svg" viewBox="0 0 240 240" fill="none">
                    <circle
                      cx="120"
                      cy="120"
                      r="96"
                      stroke="rgba(46, 94, 84, 0.14)"
                      stroke-width="1.2"
                      stroke-dasharray="4 8"
                    />
                    <circle
                      class="orbit-inner-ring"
                      cx="120"
                      cy="120"
                      r="68"
                      stroke="rgba(194, 125, 82, 0.18)"
                      stroke-width="1.2"
                      stroke-dasharray="2 6"
                    />
                    <path
                      d="M 46 68 A 96 96 0 0 1 178 46"
                      stroke="#c7d6cf"
                      stroke-width="6"
                      stroke-linecap="round"
                      opacity="0.45"
                    />
                    <path
                      d="M 182 142 A 68 68 0 0 1 86 178"
                      stroke="#dfc3ae"
                      stroke-width="4"
                      stroke-linecap="round"
                      opacity="0.42"
                    />
                  </svg>
                </span>
              </span>
            </div>
            <div class="hero-preview">
              <HeroFlow @step-change="onHeroStepChange" />
            </div>
          </div>

          <p class="hero-note">
            Alat bantu dokumentasi dan pemantauan visual. Hasilnya perlu ditinjau tenaga kesehatan
            dan bukan diagnosis.
          </p>
        </div>
      </section>

      <!-- Bagian 2: Alur 3 Langkah (Putih bersih dengan hover lift) -->
      <section id="alur" class="section surface-sec" aria-labelledby="t-alur">
        <div class="wrap pad">
          <div class="section-head is-centered">
            <span class="k-accent-bar" aria-hidden="true"></span>
            <h2 id="t-alur" class="section-title">Tiga langkah tiap kunjungan</h2>
            <p class="section-intro">
              Alur ringkas agar tenaga kesehatan dapat berfokus pada dokumentasi dan peninjauan
              hasil.
            </p>
          </div>

          <svg class="step-connector" viewBox="0 0 800 16" aria-hidden="true">
            <line x1="20" y1="8" x2="780" y2="8" stroke="#e5ddd0" stroke-width="1.5" />
            <line
              class="step-connector-line"
              x1="20"
              y1="8"
              x2="780"
              y2="8"
              stroke="#2e5e54"
              stroke-width="1.5"
              pathLength="100"
            />
            <circle cx="20" cy="8" r="3.5" fill="#2e5e54" />
            <circle cx="400" cy="8" r="3.5" fill="#2e5e54" />
            <circle cx="780" cy="8" r="3.5" fill="#2e5e54" />
          </svg>

          <div class="step-grid">
            <article class="step">
              <div class="step-top">
                <span class="step-ico-box" aria-hidden="true">
                  <svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6">
                    <circle cx="10" cy="6.5" r="3" />
                    <path d="M4.5 16.5c0-3 2.5-4.5 5.5-4.5s5.5 1.5 5.5 4.5" stroke-linecap="round" />
                  </svg>
                </span>
                <div class="step-num" aria-hidden="true">01</div>
              </div>
              <h3>Pilih pasien</h3>
              <p>Pilih pasien terdaftar atau daftarkan pasien baru sebelum memulai pemeriksaan.</p>
            </article>
            <article class="step">
              <div class="step-top">
                <span class="step-ico-box" aria-hidden="true">
                  <svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6">
                    <path d="M3.5 7.5a2 2 0 0 1 2-2h1.6l1.1-1.5h3.6l1.1 1.5h1.6a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2h-9a2 2 0 0 1-2-2v-7Z" />
                    <circle cx="10" cy="11" r="2.6" />
                  </svg>
                </span>
                <div class="step-num" aria-hidden="true">02</div>
              </div>
              <h3>Foto luka</h3>
              <p>
                Ambil foto langsung dengan kamera terpandu bayangan awal atau unggah dari galeri,
                lalu isi tanggal kunjungan.
              </p>
            </article>
            <article class="step">
              <div class="step-top">
                <span class="step-ico-box" aria-hidden="true">
                  <svg width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6">
                    <path d="M3.5 15.5h13" stroke-linecap="round" />
                    <path d="M5 12l3.2-3.2 2.8 2.2 4-5" stroke-linecap="round" stroke-linejoin="round" />
                  </svg>
                </span>
                <div class="step-num" aria-hidden="true">03</div>
              </div>
              <h3>Lihat hasil</h3>
              <p>
                Periksa area luka yang ditandai, bandingkan perubahannya sejak kunjungan pertama,
                dan tinjau ringkasannya.
              </p>
            </article>
          </div>
        </div>
      </section>

      <!-- Bagian 3: Cara Memotret Luka (Panel putih di atas band lembut + bentuk arsitektural) -->
      <section class="section guide-section" aria-labelledby="t-foto">
        <div class="wrap pad">
          <div class="guide-stage">
            <span class="guide-shape guide-shape-squircle" aria-hidden="true"></span>
            <span class="guide-shape guide-shape-pill" aria-hidden="true"></span>
            <div class="guide-panel">
            <div class="guide-head">
              <span class="k-accent-bar" aria-hidden="true"></span>
              <h2 id="t-foto" class="section-title">Cara memotret luka</h2>
              <p class="section-intro">
                Ambil foto dengan jarak, sudut, dan cahaya yang sama di setiap kunjungan. Jarak yang
                berubah bisa membuat luka tampak lebih besar atau lebih kecil.
              </p>
            </div>

            <div class="guide-list">
              <article class="guide-item">
                <div class="guide-ico-box" aria-hidden="true">
                  <svg
                    class="guide-ico"
                    viewBox="0 0 34 34"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="1.6"
                  >
                    <circle cx="17" cy="24" r="3" />
                    <g class="g-dist"><path d="M5 8h24M5 5v6M29 5v6" /></g>
                  </svg>
                </div>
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
                <div class="guide-ico-box" aria-hidden="true">
                  <svg
                    class="guide-ico"
                    viewBox="0 0 34 34"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="1.6"
                  >
                    <path d="M4 28h26" />
                    <g class="g-angle">
                      <rect x="12" y="6" width="10" height="14" rx="2" />
                      <path d="M17 20v8" />
                    </g>
                  </svg>
                </div>
                <div class="guide-body">
                  <div class="guide-num" aria-hidden="true">02</div>
                  <h3>Kamera tegak lurus</h3>
                  <p>Arahkan kamera 90° ke permukaan luka dan letakkan luka di tengah bingkai.</p>
                </div>
              </article>
              <article class="guide-item">
                <div class="guide-ico-box" aria-hidden="true">
                  <svg
                    class="guide-ico"
                    viewBox="0 0 34 34"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="1.6"
                  >
                    <g class="g-light">
                      <circle cx="17" cy="17" r="5" />
                      <path
                        d="M17 4v4M17 26v4M4 17h4M26 17h4M8 8l3 3M23 23l3 3M26 8l-3 3M11 23l-3 3"
                      />
                    </g>
                  </svg>
                </div>
                <div class="guide-body">
                  <div class="guide-num" aria-hidden="true">03</div>
                  <h3>Cahaya merata</h3>
                  <p>Hindari bayangan tajam dan pantulan cahaya.</p>
                </div>
              </article>
              <article class="guide-item">
                <div class="guide-ico-box" aria-hidden="true">
                  <svg
                    class="guide-ico"
                    viewBox="0 0 34 34"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="1.6"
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
                </div>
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
          </div>
        </div>
      </section>

      <!-- Bagian 4: Batas Sistem & Privasi (Putih bersih) -->
      <section id="batasan" class="section surface-sec" aria-labelledby="t-batasan">
        <div class="wrap pad">
          <div class="section-head">
            <div>
              <span class="k-accent-bar" aria-hidden="true"></span>
              <h2 id="t-batasan" class="section-title">Batas sistem dan data pasien</h2>
            </div>
          </div>

          <div class="info-grid">
            <div class="info">
              <div class="info-head">
                <span class="info-ico-box" aria-hidden="true">
                  <svg class="info-ico" width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6">
                    <rect x="4" y="3" width="12" height="14" rx="2" />
                    <path d="M7 7.5h6M7 10.5h6M7 13.5h4" stroke-linecap="round" />
                  </svg>
                </span>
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
                <span class="info-ico-box" aria-hidden="true">
                  <svg class="info-ico" width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6">
                    <path d="M10 2.5 16 5v4.5c0 4-2.5 6.8-6 8-3.5-1.2-6-4-6-8V5l6-2.5Z" />
                    <path d="M7.8 10.2 9.4 11.8 12.6 8.6" stroke-linecap="round" stroke-linejoin="round" />
                  </svg>
                </span>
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

      <!-- Bagian 5: Pita Penutup Pine-Teal + Lingkaran Geometris Halus -->
      <section class="closing-band" aria-labelledby="t-closing">
        <span class="closing-orb closing-orb-a" aria-hidden="true"></span>
        <span class="closing-orb closing-orb-b" aria-hidden="true"></span>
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
/* Palet Warm Linen & Sage Clinic — terisolasi untuk H1 Beranda */
.h1-page {
  --bg: #faf7f2;
  --band: #f4efe7;
  --surface: #ffffff;
  --navy: #243b35;
  --navy-hover: #1c2f2a;
  --teal: #2e5e54;
  --teal-soft: #ebf2ee;
  --border: #e5ddd0;
  --border-strong: #cec3b2;
  --text: #23211e;
  --text-2: #4e4942;
  --text-muted: #6e685f;
  --sans: 'Poppins', Inter, system-ui, sans-serif;

  --h1-teal-bright: #2e5e54;
  --h1-teal-hover: #244c44;
  --h1-lime-bar: #c27d52;
  --h1-mint-orb: #e2ebe6;
  --h1-lime-orb: #efe5d8;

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
  position: fixed;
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

/* Centered Hero + Latar Linen Hangat & Kontur Statis Halus */
.hero-section {
  position: relative;
  background: #faf7f2;
  overflow: hidden;
}

.hero-telemetry-bg {
  position: absolute;
  inset: 0;
  pointer-events: none;
  z-index: 0;
  overflow: hidden;
  opacity: 0.88;
}

.hero-telemetry-depth {
  display: block;
  width: 100%;
  height: 100%;
}

.hero-telemetry-svg {
  width: 100%;
  height: 100%;
  display: block;
}

.hero-track-line {
  stroke-dasharray: 100;
  stroke-dashoffset: 0;
}

.hero-track-pulse {
  stroke-dasharray: 14 86;
  animation: h1-warm-flow 16s linear infinite;
}

.hero-track-pulse.is-delayed {
  stroke-dasharray: 12 88;
  animation: h1-warm-flow 20s linear infinite reverse;
}

.hero-track-node {
  animation: h1-warm-node 6.5s ease-in-out infinite;
}

.hero-track-node.is-alt {
  animation-delay: -3.2s;
}

.hero {
  position: relative;
  z-index: 1;
  padding-top: 18px;
  padding-bottom: 44px;
}

.hero-head {
  max-width: 720px;
  margin: 0 auto;
  text-align: center;
}

h1 {
  font-size: clamp(29px, 3.3vw, 40px);
  line-height: 1.18;
  letter-spacing: -0.025em;
  font-weight: 700;
  color: var(--navy);
  margin: 0 auto 12px;
}

.h1-accent {
  color: var(--h1-teal-bright);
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
  font-size: 15.5px;
  line-height: 1.6;
  color: var(--text-2);
  max-width: 560px;
  margin: 0 auto;
}

.hero-actions {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 20px;
  margin-top: 20px;
  flex-wrap: wrap;
}

.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  min-height: 44px;
  padding: 10px 24px;
  max-width: 100%;
  background: var(--teal);
  color: #ffffff;
  font-size: 14px;
  font-weight: 600;
  border-radius: 999px;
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
  background: var(--h1-teal-hover);
  transform: translateY(-1px);
  box-shadow: 0 8px 18px -8px rgba(46, 94, 84, 0.32);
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

.hero-stage-wrap {
  position: relative;
  max-width: 1060px;
  margin: 24px auto 0;
  padding: 18px 12px 12px;
}

.hero-orb,
.hero-shape {
  position: absolute;
  pointer-events: none;
  z-index: 0;
  opacity: 0.36;
}

.slide-layer,
.depth-layer,
.hero-orb-shape,
.hero-shape-inner {
  display: block;
  width: 100%;
  height: 100%;
}

.hero-orb-mint {
  top: -34px;
  left: 6px;
  width: 224px;
  height: 224px;
}

.hero-orb-shape-mint {
  position: relative;
  animation: h1-warm-float-a 19s ease-in-out infinite;
}

.h1-gel-cell-svg,
.h1-lens-cluster-svg,
.h1-capsule-svg {
  width: 100%;
  height: 100%;
  display: block;
  overflow: visible;
}

.hero-orb-lime {
  right: 2px;
  bottom: -22px;
  width: 232px;
  height: 232px;
}

.hero-orb-shape-lime {
  position: relative;
  animation: h1-warm-float-b 24s ease-in-out infinite;
}

.hero-shape-pill {
  top: -12px;
  right: 12px;
  width: 204px;
  height: 80px;
}

.hero-shape-pill .slide-layer {
  transform: rotate(-12deg);
}

.hero-capsule {
  border-radius: 999px;
  background: rgba(242, 236, 226, 0.52);
  border: 1px solid var(--border);
  overflow: hidden;
  animation: h1-warm-float-c 21s ease-in-out infinite;
}

.hero-shape-plus {
  top: 162px;
  left: 34px;
  width: 88px;
  height: 88px;
}

.hero-plus-svg {
  animation: h1-warm-float-b 26s ease-in-out infinite reverse;
}

.h1-reticle-ring {
  transform-origin: 48px 48px;
  animation: h1-warm-spin 42s linear infinite reverse;
}

.hero-shape-arc {
  bottom: -30px;
  left: 20px;
  width: 204px;
  height: 204px;
}

.hero-orbit-svg {
  animation: h1-warm-spin 42s linear infinite;
}

@keyframes h1-warm-flow {
  from {
    stroke-dashoffset: 0;
  }
  to {
    stroke-dashoffset: -100;
  }
}

@keyframes h1-warm-node {
  0%,
  100% {
    opacity: 0.42;
  }
  50% {
    opacity: 0.85;
  }
}

@keyframes h1-warm-float-a {
  0%,
  100% {
    transform: translate3d(0, 0, 0) rotate(0deg);
  }
  50% {
    transform: translate3d(6px, -8px, 0) rotate(2deg);
  }
}

@keyframes h1-warm-float-b {
  0%,
  100% {
    transform: translate3d(0, 0, 0);
  }
  50% {
    transform: translate3d(-7px, 6px, 0);
  }
}

@keyframes h1-warm-float-c {
  0%,
  100% {
    transform: translate3d(0, 0, 0);
  }
  50% {
    transform: translate3d(-5px, -6px, 0);
  }
}

@keyframes h1-warm-spin {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}

.hero-preview {
  position: relative;
  z-index: 2;
  min-width: 0;
  width: 100%;
  max-width: 676px;
  margin: 0 auto;
}

.hero-note {
  margin: 10px auto 0;
  max-width: 540px;
  text-align: center;
  color: var(--text-muted);
  font-size: 13px;
  line-height: 1.5;
}

/* Sections */
.section {
  border-top: 1px solid var(--border);
}

#alur {
  scroll-margin-top: 76px;
}

.surface-sec {
  background: var(--surface);
}

.pad {
  padding-top: 48px;
  padding-bottom: 52px;
}

.k-accent-bar {
  display: inline-block;
  width: 32px;
  height: 3px;
  border-radius: 2px;
  background: var(--h1-lime-bar);
  margin-bottom: 10px;
}

.section-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  gap: 24px;
  margin-bottom: 24px;
}

.section-head.is-centered {
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 8px;
  max-width: 580px;
  margin: 0 auto 24px;
}

.section-head.is-centered .k-accent-bar {
  margin-bottom: 2px;
}

.section-title {
  font-size: 24px;
  line-height: 1.25;
  letter-spacing: -0.02em;
  font-weight: 700;
  color: var(--navy);
  margin-bottom: 6px;
}

.section-head .section-title,
.guide-head .section-title {
  margin-bottom: 0;
}

.section-intro {
  max-width: 520px;
  color: var(--text-2);
  font-size: var(--fs-md);
  line-height: 1.6;
}

/* Step Connector & Elevated Step Cards */
.step-connector {
  display: block;
  width: 100%;
  height: 16px;
  margin-bottom: 14px;
}

.step-connector-line {
  stroke-dasharray: 100;
  stroke-dashoffset: 0;
}

.step-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 18px;
}

.step {
  padding: 24px;
  min-width: 0;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 18px;
  box-shadow: 0 8px 22px -16px rgba(35, 33, 30, 0.12);
  transition:
    transform var(--dur) cubic-bezier(0.16, 1, 0.3, 1),
    box-shadow var(--dur) ease,
    border-color var(--dur) ease;
}

.step:hover {
  transform: translateY(-3px);
  border-color: rgba(46, 94, 84, 0.35);
  box-shadow: 0 14px 28px -16px rgba(35, 33, 30, 0.15);
}

.step-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.step-ico-box {
  width: 40px;
  height: 40px;
  border-radius: 12px;
  background: var(--teal-soft);
  color: var(--teal);
  display: grid;
  place-items: center;
  flex: none;
}

.step-num {
  font-family: var(--mono);
  font-variant-numeric: tabular-nums;
  font-size: 16px;
  font-weight: 700;
  color: var(--teal);
  line-height: 1.2;
}

.step h3 {
  font-size: 16.5px;
  letter-spacing: -0.015em;
  color: var(--navy);
  margin: 14px 0 6px;
  font-weight: 700;
}

.step p {
  font-size: var(--fs-sm);
  line-height: 1.6;
  color: var(--text-2);
}

/* Section 3: Kemenkes Panel di atas permukaan titik & kontur klinis */
.guide-section {
  position: relative;
  overflow: hidden;
  background: var(--band);
}

.guide-section .wrap {
  position: relative;
  z-index: 1;
}

.guide-stage {
  position: relative;
}

.guide-shape {
  position: absolute;
  pointer-events: none;
  z-index: 0;
}

.guide-shape-squircle {
  top: -34px;
  left: -38px;
  width: 164px;
  height: 164px;
  border-radius: 44% 56% 48% 52% / 54% 46% 52% 48%;
  background: var(--h1-mint-orb);
  border: 1px solid var(--border);
  opacity: 0.32;
  animation: h1-warm-float-a 20s ease-in-out infinite;
}

.guide-shape-pill {
  right: -34px;
  bottom: -26px;
  width: 172px;
  height: 70px;
  border-radius: 999px;
  background: var(--h1-lime-orb);
  border: 1px solid var(--border);
  transform: rotate(-8deg);
  opacity: 0.32;
  animation: h1-warm-float-b 22s ease-in-out infinite;
}

.guide-panel {
  position: relative;
  z-index: 1;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 22px;
  padding: 34px 36px;
  box-shadow: 0 12px 32px -18px rgba(35, 33, 30, 0.1);
}

.guide-head {
  max-width: 600px;
  margin-bottom: 24px;
}

.guide-head .section-intro {
  margin-top: 8px;
  max-width: 580px;
}

.guide-list {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px 24px;
}

.guide-item {
  display: grid;
  grid-template-columns: 46px minmax(0, 1fr);
  gap: 14px;
  align-items: start;
  padding: 12px;
  border-radius: 14px;
  min-width: 0;
  transition: background-color var(--dur);
}

.guide-item:hover {
  background: var(--bg);
}

.guide-ico-box {
  width: 46px;
  height: 46px;
  border-radius: 12px;
  background: var(--teal-soft);
  color: var(--teal);
  display: grid;
  place-items: center;
  flex: none;
}

.guide-ico {
  width: 26px;
  height: 26px;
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

.guide-body {
  min-width: 0;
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
  font-weight: 700;
  color: var(--navy);
  margin: 3px 0 4px;
  line-height: 1.35;
}

.guide-item p {
  font-size: var(--fs-sm);
  line-height: 1.55;
  color: var(--text-2);
}

.photo-retake {
  margin-top: 22px;
  padding-top: 18px;
  border-top: 1px solid var(--border);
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
  border-radius: 18px;
  background: var(--surface);
  padding: 26px;
  min-width: 0;
  box-shadow: 0 8px 24px -16px rgba(35, 33, 30, 0.08);
}

.info-head {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
}

.info-ico-box {
  width: 38px;
  height: 38px;
  border-radius: 10px;
  background: var(--teal-soft);
  color: var(--teal);
  display: grid;
  place-items: center;
  flex: none;
}

.info-ico {
  color: var(--teal);
  flex: none;
}

.info h3 {
  font-size: 17px;
  letter-spacing: -0.015em;
  font-weight: 700;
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
  padding: 10px 14px;
  background: var(--bg);
  border-radius: 12px;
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

/* Closing Pine-Teal Band + Subtle Geometric Circles */
.closing-band {
  position: relative;
  overflow: hidden;
  background: var(--navy);
  color: #ffffff;
  padding: 44px 0;
}

.closing-orb {
  position: absolute;
  border-radius: 50%;
  pointer-events: none;
}

.closing-orb-a {
  width: 220px;
  height: 220px;
  top: -110px;
  left: -40px;
  background: rgba(235, 242, 238, 0.07);
}

.closing-orb-b {
  width: 170px;
  height: 170px;
  bottom: -85px;
  right: 8%;
  background: rgba(242, 236, 226, 0.08);
}

.closing-in {
  position: relative;
  z-index: 1;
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
  font-size: 23px;
  font-weight: 700;
  color: #ffffff;
  letter-spacing: -0.02em;
  margin-bottom: 6px;
}

.closing-copy p {
  font-size: var(--fs-md);
  color: #e6dfd3;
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
  box-shadow: 0 8px 20px rgba(0, 0, 0, 0.2);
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
  font-weight: 700;
  color: var(--navy);
}

.footer-brand span {
  font-weight: 400;
  color: var(--text-muted);
}

/* Responsive */
@media (max-width: 1000px) {
  .step-grid {
    gap: 14px;
  }
  .guide-panel {
    padding: 26px 24px;
  }
  .section-head {
    flex-direction: column;
    align-items: flex-start;
    gap: 8px;
  }
  .section-head.is-centered {
    align-items: center;
  }
}

@media (max-width: 760px) {
  .hero-orb-shape-mint,
  .hero-orb-shape-lime,
  .hero-capsule,
  .hero-plus-svg,
  .hero-orbit-svg,
  .orbit-inner-ring,
  .orbit-trace-ring,
  .h1-gel-core,
  .h1-gel-caustic,
  .h1-gel-sat,
  .h1-back-prism,
  .h1-sub-lens,
  .h1-capsule-ribs,
  .h1-reticle-ring,
  .hero-track-pulse,
  .hero-track-node {
    animation: none;
  }
  .section,
  .closing-band {
    content-visibility: auto;
    contain-intrinsic-size: 1px 420px;
  }
  .wrap {
    padding: 0 16px;
  }
  .hero {
    padding-top: 20px;
    padding-bottom: 28px;
  }
  .hero-head {
    text-align: left;
  }
  h1 {
    font-size: 27px;
    margin-bottom: 10px;
  }
  .hero-copy {
    font-size: var(--fs-md);
    line-height: 1.55;
    margin: 0;
  }
  .hero-actions {
    justify-content: flex-start;
    margin-top: 16px;
    gap: 14px;
  }
  .hero-stage-wrap {
    margin-top: 20px;
    padding: 4px 0 0;
  }
  .depth-layer {
    transform: none !important;
  }
  .hero-orb-mint {
    width: 148px;
    height: 148px;
    top: -22px;
    left: -32px;
  }
  .hero-orb-lime {
    width: 136px;
    height: 136px;
    right: -26px;
    bottom: -16px;
  }
  .hero-shape-pill {
    width: 118px;
    height: 46px;
    top: 4px;
    right: -30px;
  }
  .hero-shape-plus {
    width: 50px;
    height: 50px;
    top: 132px;
    left: -20px;
  }
  .hero-shape-arc,
  .guide-shape {
    display: none;
  }
  .hero-note {
    margin-top: 14px;
    padding-top: 10px;
    text-align: left;
  }
  .pad {
    padding-top: 28px;
    padding-bottom: 32px;
  }
  .section-head.is-centered {
    align-items: flex-start;
    text-align: left;
    margin-bottom: 16px;
  }
  .section-title {
    font-size: 21px;
  }
  .step-connector {
    display: none;
  }
  .step-grid,
  .info-grid,
  .guide-list {
    grid-template-columns: minmax(0, 1fr);
    gap: 12px;
  }
  .step {
    padding: 18px;
  }
  .step:hover {
    transform: none;
  }
  .guide-panel {
    padding: 20px 16px;
    border-radius: 18px;
  }
  .guide-head {
    margin-bottom: 16px;
  }
  .guide-item {
    grid-template-columns: 42px minmax(0, 1fr);
    gap: 12px;
    padding: 8px 0;
    border-radius: 0;
  }
  .guide-item:hover {
    background: transparent;
  }
  .guide-item + .guide-item {
    border-top: 1px solid var(--border);
    padding-top: 14px;
  }
  .guide-ico-box {
    width: 42px;
    height: 42px;
  }
  .photo-retake {
    margin-top: 14px;
    padding-top: 14px;
  }
  .info {
    padding: 18px;
  }
  .closing-band {
    padding: 30px 0;
  }
  .closing-copy h2 {
    font-size: 20px;
  }
  .btn-light {
    width: 100%;
  }
}

@media (prefers-reduced-motion: reduce) {
  .hero-orb-shape-mint,
  .hero-orb-shape-lime,
  .hero-capsule,
  .hero-plus-svg,
  .hero-orbit-svg,
  .orbit-inner-ring,
  .orbit-trace-ring,
  .h1-gel-core,
  .h1-gel-caustic,
  .h1-gel-sat,
  .h1-back-prism,
  .h1-sub-lens,
  .h1-capsule-ribs,
  .h1-reticle-ring,
  .hero-track-pulse,
  .hero-track-node,
  .guide-shape-squircle,
  .guide-shape-pill {
    animation: none !important;
  }
  .slide-layer,
  .depth-layer {
    transition: none !important;
    transform: none !important;
  }
  .guide-ico .g-dist,
  .guide-ico .g-angle,
  .guide-ico .g-light,
  .guide-ico .g-filter {
    transition: none;
    transform: none;
  }
  .skip-link,
  .btn,
  .arrow,
  .text-link,
  .guide-item,
  .step {
    transition: none;
  }
  .step:hover {
    transform: none;
  }
}
</style>
