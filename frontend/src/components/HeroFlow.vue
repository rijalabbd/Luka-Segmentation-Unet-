<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import AreaComparisonBars from '@/components/AreaComparisonBars.vue'
import TrendBadge from '@/components/TrendBadge.vue'
import type { VisitRecord } from '@/types/patient'
import { buildH5Verdict } from '@/utils/h5Summary'

interface FlowStep {
  num: string
  short: string
  title: string
  sub: string
}

const STEP_MS = 4600

const STEPS: FlowStep[] = [
  { num: '01', short: '1 · Foto', title: 'Foto luka', sub: 'Kamera langsung atau galeri' },
  {
    num: '02',
    short: '2 · Tandai',
    title: 'Penandaan area',
    sub: 'Deteksi otomatis + penggaris opsional',
  },
  { num: '03', short: '3 · Bandingkan', title: 'Bandingkan luas', sub: 'Awal dibanding sekarang' },
  {
    num: '04',
    short: '4 · Ringkasan',
    title: 'Ringkasan dua audiens',
    sub: 'Untuk tenaga kesehatan & pasien',
  },
]

const PREVIEW_VISIT_BASE: Omit<
  VisitRecord,
  | 'id'
  | 'visit_date'
  | 'visit_index'
  | 'n_wound_px'
  | 'area_pct'
  | 'delta_area'
  | 'pac'
  | 'trend_status'
  | 'pac_rel'
  | 'pac_basis'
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

const activeIdx = ref(0)
const stepKey = ref(0)
const userPaused = ref(false)
const hoverPaused = ref(false)
const motionReduced = ref(false)
const userNavigated = ref(false)
const stepRefs = ref<HTMLButtonElement[]>([])

let timer: ReturnType<typeof setTimeout> | null = null
let reducedMq: MediaQueryList | null = null

const currentStep = computed(() => STEPS[activeIdx.value] ?? STEPS[0]!)
const isRunning = computed(() => !userPaused.value && !hoverPaused.value && !motionReduced.value)

function clearTimer() {
  if (timer) {
    clearTimeout(timer)
    timer = null
  }
}

function schedule() {
  clearTimer()
  if (isRunning.value) {
    timer = setTimeout(() => {
      goTo((activeIdx.value + 1) % STEPS.length, false)
    }, STEP_MS)
  }
}

function goTo(index: number, fromUser = true) {
  const safe = ((index % STEPS.length) + STEPS.length) % STEPS.length
  activeIdx.value = safe
  stepKey.value++
  if (fromUser) {
    userNavigated.value = true
  }
  schedule()
}

function togglePause() {
  userPaused.value = !userPaused.value
  stepKey.value++
  schedule()
}

function onMouseEnter() {
  hoverPaused.value = true
  schedule()
}

function onMouseLeave() {
  hoverPaused.value = false
  schedule()
}

function onFocusIn() {
  hoverPaused.value = true
  schedule()
}

function onFocusOut() {
  hoverPaused.value = false
  schedule()
}

function onVisibilityChange() {
  hoverPaused.value = typeof document !== 'undefined' && document.hidden
  schedule()
}

function onReducedMotionChange(e: MediaQueryListEvent) {
  motionReduced.value = e.matches
  schedule()
}

function onStepperKeydown(e: KeyboardEvent, idx: number) {
  let nextIdx: number | null = null
  if (e.key === 'ArrowRight') nextIdx = (idx + 1) % STEPS.length
  else if (e.key === 'ArrowLeft') nextIdx = (idx - 1 + STEPS.length) % STEPS.length
  else if (e.key === 'Home') nextIdx = 0
  else if (e.key === 'End') nextIdx = STEPS.length - 1

  if (nextIdx !== null) {
    e.preventDefault()
    goTo(nextIdx, true)
    stepRefs.value[nextIdx]?.focus()
  }
}

function setStepRef(el: unknown, i: number) {
  if (el instanceof HTMLButtonElement) {
    stepRefs.value[i] = el
  }
}

onMounted(() => {
  if (typeof window !== 'undefined' && typeof window.matchMedia === 'function') {
    reducedMq = window.matchMedia('(prefers-reduced-motion: reduce)')
    motionReduced.value = reducedMq.matches
    reducedMq.addEventListener?.('change', onReducedMotionChange)
  }
  if (typeof document !== 'undefined') {
    document.addEventListener('visibilitychange', onVisibilityChange)
  }
  schedule()
})

onBeforeUnmount(() => {
  clearTimer()
  reducedMq?.removeEventListener?.('change', onReducedMotionChange)
  if (typeof document !== 'undefined') {
    document.removeEventListener('visibilitychange', onVisibilityChange)
  }
})
</script>

<template>
  <div class="hf-shell">
    <div class="hf-backdrop" aria-hidden="true"></div>
    <div
      class="hf-card"
      :class="{ 'is-paused': !isRunning }"
      :style="{ '--step-ms': `${STEP_MS}ms` }"
      role="region"
      aria-roledescription="carousel"
      aria-label="Pratinjau alur satu kunjungan WoundAI"
      @mouseenter="onMouseEnter"
      @mouseleave="onMouseLeave"
      @focusin="onFocusIn"
      @focusout="onFocusOut"
    >
      <div class="hf-head">
        <div class="hf-head-copy">
          <div class="hf-title">Alur satu kunjungan</div>
          <div class="hf-sub">Dari foto luka sampai ringkasan perkembangan</div>
        </div>
        <button
          type="button"
          class="hf-toggle"
          :aria-pressed="userPaused"
          :aria-label="userPaused ? 'Putar pratinjau otomatis' : 'Jeda pratinjau otomatis'"
          @click="togglePause"
        >
          <svg
            v-if="userPaused"
            width="14"
            height="14"
            viewBox="0 0 16 16"
            fill="currentColor"
            aria-hidden="true"
          >
            <path d="M4.5 3.2v9.6l8-4.8-8-4.8Z" />
          </svg>
          <svg
            v-else
            width="14"
            height="14"
            viewBox="0 0 16 16"
            fill="currentColor"
            aria-hidden="true"
          >
            <rect x="3.5" y="3" width="3" height="10" rx="1" />
            <rect x="9.5" y="3" width="3" height="10" rx="1" />
          </svg>
          <span>{{ userPaused ? 'Putar' : 'Jeda' }}</span>
        </button>
      </div>

      <div class="hf-stage">
        <Transition name="hf-swap" mode="out-in">
          <div
            :key="activeIdx"
            class="hf-slide"
            :aria-live="userNavigated ? 'polite' : 'off'"
          >
            <div class="hf-slide-head">
              <span class="hf-num" aria-hidden="true">{{ currentStep.num }}</span>
              <span class="hf-slide-title">{{ currentStep.title }}</span>
              <span class="hf-slide-sub">{{ currentStep.sub }}</span>
            </div>

            <!-- Slide 1: Foto luka + bayangan awal -->
            <div
              v-if="activeIdx === 0"
              class="hf-viewport"
              role="img"
              aria-label="Ilustrasi kamera langsung dengan garis bantu bayangan foto awal"
            >
              <svg class="hf-svg" viewBox="0 0 320 164" preserveAspectRatio="xMidYMid meet">
                <ellipse cx="160" cy="82" rx="108" ry="60" fill="#e6c8b2" opacity="0.55" />
                <ellipse cx="160" cy="82" rx="44" ry="26" fill="#9b5f4f" opacity="0.45" />
                <path
                  d="M122 81c3-13 21-21 41-19 20 2 35 12 33 24-2 13-22 21-42 19-20-2-35-11-32-24Z"
                  fill="#7c2f2d"
                  stroke="#5d1f1e"
                  stroke-width="1.5"
                />
                <g class="hf-ghost-ring">
                  <path
                    d="M122 81c3-13 21-21 41-19 20 2 35 12 33 24-2 13-22 21-42 19-20-2-35-11-32-24Z"
                    fill="none"
                    stroke="#ffffff"
                    stroke-width="2.2"
                    stroke-dasharray="5 4"
                    opacity="0.92"
                  />
                  <line x1="153" y1="82" x2="167" y2="82" stroke="#ffffff" stroke-width="1.4" opacity="0.9" />
                  <line x1="160" y1="75" x2="160" y2="89" stroke="#ffffff" stroke-width="1.4" opacity="0.9" />
                </g>
              </svg>
              <span class="hf-corner tl" aria-hidden="true"></span>
              <span class="hf-corner tr" aria-hidden="true"></span>
              <span class="hf-corner bl" aria-hidden="true"></span>
              <span class="hf-corner br" aria-hidden="true"></span>
              <span class="hf-pill-tag hf-pill-bottom">
                Kamera langsung · jarak &amp; sudut konsisten
              </span>
            </div>

            <!-- Slide 2: Penandaan area + penggaris opsional -->
            <div
              v-else-if="activeIdx === 1"
              class="hf-viewport"
              role="img"
              aria-label="Ilustrasi pemindaian penandaan area luka dan skala penggaris opsional"
            >
              <svg class="hf-svg" viewBox="0 0 320 164" preserveAspectRatio="xMidYMid meet">
                <ellipse cx="160" cy="82" rx="108" ry="60" fill="#e6c8b2" opacity="0.55" />
                <ellipse cx="160" cy="82" rx="44" ry="26" fill="#9b5f4f" opacity="0.45" />
                <path
                  d="M122 81c3-13 21-21 41-19 20 2 35 12 33 24-2 13-22 21-42 19-20-2-35-11-32-24Z"
                  fill="#7c2f2d"
                />
                <g class="hf-mask-reveal">
                  <path
                    d="M122 81c3-13 21-21 41-19 20 2 35 12 33 24-2 13-22 21-42 19-20-2-35-11-32-24Z"
                    fill="#16a34a"
                    fill-opacity="0.38"
                    stroke="#15803d"
                    stroke-width="2.5"
                  />
                  <line x1="204" y1="114" x2="272" y2="114" stroke="#ffffff" stroke-width="2" />
                  <line x1="204" y1="109" x2="204" y2="119" stroke="#ffffff" stroke-width="2" />
                  <line x1="238" y1="111" x2="238" y2="117" stroke="#ffffff" stroke-width="1.6" />
                  <line x1="272" y1="109" x2="272" y2="119" stroke="#ffffff" stroke-width="2" />
                </g>
              </svg>
              <div class="hf-scan-beam" aria-hidden="true"></div>
              <span class="hf-pill-tag hf-pill-bottom hf-pill-teal">
                Area luka ditandai · cm² opsional
              </span>
            </div>

            <!-- Slide 3: Bandingkan luas (komponen H4/H5 asli) -->
            <div v-else-if="activeIdx === 2" class="hf-compare-panel">
              <div class="hf-compare-top">
                <TrendBadge
                  v-if="previewVerdict.badge"
                  :tone="previewVerdict.badge.tone"
                  :label="previewVerdict.badge.label"
                />
                <p class="hf-compare-sentence">{{ previewVerdict.sentence }}</p>
              </div>
              <div v-if="previewVerdict.barsParams" class="hf-bars-reveal">
                <AreaComparisonBars
                  :awal="previewVerdict.barsParams.awal"
                  :sekarang="previewVerdict.barsParams.sekarang"
                  :unit="previewVerdict.barsParams.unit"
                  :trend-class="previewVerdict.trendClass"
                />
              </div>
              <p class="hf-compare-note">
                Persentase luas foto · satuan cm² muncul bila penggaris dikalibrasi
              </p>
            </div>

            <!-- Slide 4: Ringkasan dua audiens -->
            <div v-else class="hf-notes">
              <div class="hf-note-item">
                <div class="hf-note-role">Catatan tenaga kesehatan</div>
                <p>
                  Area luka terukur mengecil dari 5,0% menjadi 3,5% (30% lebih kecil sejak kunjungan
                  pertama). Tetap lakukan pemeriksaan klinis langsung.
                </p>
              </div>
              <div class="hf-note-item">
                <div class="hf-note-role is-patient">Penjelasan untuk pasien</div>
                <p>
                  Area luka terlihat lebih kecil dibanding pemeriksaan awal. Lanjutkan perawatan luka
                  sesuai anjuran tenaga kesehatan.
                </p>
              </div>
            </div>
          </div>
        </Transition>
      </div>

      <div class="hf-stepper" role="group" aria-label="Pilih langkah pratinjau">
        <button
          v-for="(st, i) in STEPS"
          :key="st.num"
          :ref="(el) => setStepRef(el, i)"
          type="button"
          class="hf-step-btn"
          :class="{ done: i < activeIdx, on: i === activeIdx }"
          :aria-current="i === activeIdx ? 'step' : undefined"
          @click="goTo(i, true)"
          @keydown="onStepperKeydown($event, i)"
        >
          <span class="hf-step-track" aria-hidden="true">
            <span v-if="i === activeIdx" :key="`bar-${stepKey}`" class="hf-step-fill"></span>
          </span>
          <span class="hf-step-label">{{ st.short }}</span>
        </button>
      </div>

      <div class="hf-foot">
        <span class="hf-caption">Contoh tampilan · bukan data pasien</span>
      </div>
    </div>
  </div>
</template>

<style scoped>
.hf-shell {
  position: relative;
  width: 100%;
  min-width: 0;
  padding: 0 8px 8px 0;
}

.hf-backdrop {
  position: absolute;
  inset: 10px 0 0 10px;
  background: var(--teal-soft);
  border-radius: var(--radius-lg);
  z-index: 0;
}

.hf-card {
  position: relative;
  z-index: 1;
  width: 100%;
  min-width: 0;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  box-shadow: 0 14px 34px rgba(15, 41, 66, 0.08);
  padding: 18px 20px 14px;
}

.hf-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--border);
}

.hf-head-copy {
  min-width: 0;
}

.hf-title {
  font-size: 14.5px;
  font-weight: 650;
  color: var(--navy);
  line-height: 1.3;
}

.hf-sub {
  font-size: 12.5px;
  color: var(--text-muted);
  margin-top: 2px;
  line-height: 1.4;
}

.hf-toggle {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  min-height: 44px;
  min-width: 44px;
  padding: 0 12px;
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  color: var(--navy);
  font-family: inherit;
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  flex: none;
  transition:
    background-color var(--dur),
    border-color var(--dur),
    color var(--dur);
}

.hf-toggle:hover {
  background: var(--teal-soft);
  border-color: var(--teal);
  color: var(--teal);
}

.hf-stage {
  margin-top: 12px;
  min-height: 224px;
  overflow: hidden;
  min-width: 0;
}

.hf-slide {
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-width: 0;
}

.hf-slide-head {
  display: flex;
  align-items: baseline;
  gap: 8px;
  flex-wrap: wrap;
  min-width: 0;
}

.hf-num {
  font-family: var(--mono);
  font-variant-numeric: tabular-nums;
  font-size: 15px;
  font-weight: 700;
  color: var(--teal);
}

.hf-slide-title {
  font-size: 15.5px;
  font-weight: 650;
  color: var(--navy);
}

.hf-slide-sub {
  font-size: 12.5px;
  color: var(--text-muted);
  margin-left: auto;
}

.hf-viewport {
  position: relative;
  width: 100%;
  height: 164px;
  border-radius: var(--radius);
  overflow: hidden;
  background: radial-gradient(circle at 50% 48%, #ebd2bf 0%, #d7b69f 72%, #c39d83 100%);
}

.hf-svg {
  display: block;
  width: 100%;
  height: 100%;
}

.hf-corner {
  position: absolute;
  width: 12px;
  height: 12px;
  border-color: var(--navy);
  border-style: solid;
  border-width: 0;
  animation: hf-brackets-lock 2s cubic-bezier(0.16, 1, 0.3, 1) forwards;
}

.hf-corner.tl {
  top: 10px;
  left: 10px;
  border-top-width: 2px;
  border-left-width: 2px;
}

.hf-corner.tr {
  top: 10px;
  right: 10px;
  border-top-width: 2px;
  border-right-width: 2px;
}

.hf-corner.bl {
  bottom: 10px;
  left: 10px;
  border-bottom-width: 2px;
  border-left-width: 2px;
}

.hf-corner.br {
  bottom: 10px;
  right: 10px;
  border-bottom-width: 2px;
  border-right-width: 2px;
}

.hf-pill-tag {
  position: absolute;
  font-size: 12px;
  font-weight: 600;
  line-height: 1.3;
  padding: 4px 10px;
  border-radius: var(--radius-sm);
  color: var(--navy);
  background: rgba(255, 255, 255, 0.96);
  max-width: calc(100% - 48px);
}

.hf-pill-bottom {
  bottom: 12px;
  left: 26px;
}

.hf-pill-teal {
  color: var(--teal);
  background: var(--teal-soft);
}

/* Slide 1 Animations */
.hf-ghost-ring {
  transform-box: fill-box;
  transform-origin: center;
  animation: hf-ghost-align 2s cubic-bezier(0.16, 1, 0.3, 1) forwards;
}

@keyframes hf-ghost-align {
  0% {
    opacity: 0.4;
    transform: translate(18px, -10px) scale(1.07);
  }
  100% {
    opacity: 0.92;
    transform: translate(0, 0) scale(1);
  }
}

@keyframes hf-brackets-lock {
  0% {
    opacity: 0.55;
    transform: scale(1.03);
  }
  100% {
    opacity: 1;
    transform: scale(1);
  }
}

/* Slide 2 Animations */
.hf-scan-beam {
  position: absolute;
  inset: 0 auto 0 0;
  width: 34%;
  background: linear-gradient(
    90deg,
    rgba(31, 99, 104, 0),
    rgba(31, 99, 104, 0.32),
    rgba(22, 163, 74, 0.72)
  );
  border-right: 2px solid #ffffff;
  pointer-events: none;
  animation: hf-scan-sweep 1.75s cubic-bezier(0.22, 1, 0.36, 1) forwards;
}

.hf-mask-reveal {
  animation: hf-clip-reveal 1.75s cubic-bezier(0.22, 1, 0.36, 1) forwards;
}

@keyframes hf-scan-sweep {
  0% {
    opacity: 0;
    transform: translateX(-100%);
  }
  15%,
  85% {
    opacity: 1;
  }
  100% {
    opacity: 0;
    transform: translateX(300%);
  }
}

@keyframes hf-clip-reveal {
  0% {
    clip-path: inset(0 100% 0 0);
  }
  100% {
    clip-path: inset(0 0 0 0);
  }
}

/* Slide 3: Real H4/H5 components */
.hf-compare-panel {
  background: var(--bg);
  border-radius: var(--radius);
  padding: 12px 14px;
  min-width: 0;
}

.hf-compare-top {
  display: grid;
  gap: 6px;
  justify-items: start;
  animation: hf-rise-in 0.38s cubic-bezier(0.16, 1, 0.3, 1) 0.06s both;
}

.hf-compare-sentence {
  margin: 0;
  font-size: 15px;
  font-weight: 650;
  color: var(--navy);
  line-height: 1.35;
}

.hf-bars-reveal {
  width: 100%;
  max-width: 560px;
  min-width: 0;
  overflow-x: auto;
  animation: hf-bars-sweep 0.52s cubic-bezier(0.16, 1, 0.3, 1) 0.14s both;
}

.hf-compare-note {
  margin: 10px 0 0;
  font-size: 12px;
  color: var(--text-muted);
  line-height: 1.4;
}

@keyframes hf-rise-in {
  from {
    opacity: 0;
    transform: translateY(8px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes hf-bars-sweep {
  0% {
    opacity: 0.35;
    clip-path: inset(0 100% 0 0);
  }
  100% {
    opacity: 1;
    clip-path: inset(0 0 0 0);
  }
}

/* Slide 4: Dual audience notes */
.hf-notes {
  background: var(--bg);
  border-radius: var(--radius);
  padding: 4px 14px;
}

.hf-note-item {
  padding: 10px 0;
  animation: hf-note-slide 0.42s cubic-bezier(0.16, 1, 0.3, 1) both;
}

.hf-note-item:nth-child(2) {
  border-top: 1px solid var(--border);
  animation-delay: 0.18s;
}

.hf-note-role {
  font-size: 12px;
  font-weight: 700;
  color: var(--teal);
  margin-bottom: 3px;
}

.hf-note-role.is-patient {
  color: var(--navy);
}

.hf-note-item p {
  margin: 0;
  font-size: 13px;
  line-height: 1.5;
  color: var(--text-2);
}

@keyframes hf-note-slide {
  from {
    opacity: 0;
    transform: translateX(12px);
  }
  to {
    opacity: 1;
    transform: translateX(0);
  }
}

/* Transition between slides */
.hf-swap-enter-active {
  transition:
    opacity 200ms cubic-bezier(0.16, 1, 0.3, 1),
    transform 200ms cubic-bezier(0.16, 1, 0.3, 1);
}

.hf-swap-leave-active {
  transition:
    opacity 130ms ease-in,
    transform 130ms ease-in;
}

.hf-swap-enter-from {
  opacity: 0;
  transform: translateX(10px);
}

.hf-swap-leave-to {
  opacity: 0;
  transform: translateX(-10px);
}

/* Stepper */
.hf-stepper {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
  margin-top: 12px;
}

.hf-step-btn {
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 6px;
  min-height: 44px;
  min-width: 0;
  background: transparent;
  border: 0;
  padding: 6px 4px;
  text-align: left;
  font-family: inherit;
  cursor: pointer;
  color: var(--text-muted);
  border-radius: var(--radius-sm);
  transition:
    color var(--dur),
    background-color var(--dur);
}

.hf-step-btn:hover {
  color: var(--navy);
  background: var(--bg);
}

.hf-step-track {
  display: block;
  width: 100%;
  height: 3px;
  background: var(--border);
  border-radius: 2px;
  position: relative;
  overflow: hidden;
}

.hf-step-btn.done .hf-step-track {
  background: var(--teal);
}

.hf-step-fill {
  position: absolute;
  inset: 0;
  background: var(--teal);
  transform-origin: left;
  animation: hf-progress var(--step-ms) linear forwards;
}

.is-paused .hf-step-fill {
  animation-play-state: paused;
}

@keyframes hf-progress {
  from {
    transform: scaleX(0);
  }
  to {
    transform: scaleX(1);
  }
}

.hf-step-label {
  display: block;
  font-size: 12px;
  font-weight: 500;
  line-height: 1.25;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.hf-step-btn.on .hf-step-label {
  color: var(--navy);
  font-weight: 650;
}

.hf-foot {
  margin-top: 6px;
  padding-top: 8px;
  border-top: 1px solid var(--border);
  display: flex;
  justify-content: flex-end;
}

.hf-caption {
  font-size: 12px;
  color: var(--text-muted);
}

@media (max-width: 760px) {
  .hf-shell {
    padding: 0;
  }
  .hf-backdrop {
    display: none;
  }
  .hf-card {
    padding: 14px 14px 12px;
    box-shadow: 0 8px 22px rgba(15, 41, 66, 0.06);
  }
  .hf-slide-sub {
    display: none;
  }
  .hf-stage {
    min-height: 218px;
  }
}

@media (max-width: 460px) {
  .hf-stepper {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 6px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .hf-ghost-ring,
  .hf-corner,
  .hf-mask-reveal,
  .hf-compare-top,
  .hf-bars-reveal,
  .hf-note-item,
  .hf-step-fill {
    animation: none;
    opacity: 1;
    transform: none;
    clip-path: none;
  }
  .hf-scan-beam {
    display: none;
  }
  .hf-step-btn.on .hf-step-track {
    background: var(--teal);
  }
  .hf-swap-enter-active,
  .hf-swap-leave-active,
  .hf-toggle,
  .hf-step-btn {
    transition: none;
  }
}
</style>
