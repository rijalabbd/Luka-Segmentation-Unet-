<script setup lang="ts">
import '@fontsource/poppins/400.css'
import '@fontsource/poppins/500.css'
import '@fontsource/poppins/600.css'
import '@fontsource/poppins/700.css'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import {
  ApiError,
  createPatient,
  fetchNextRmCode,
  fetchPatients,
} from '@/api/patients'
import { formatPatientTrendBadge } from '@/lib/trenLabels'
import WarmAmbientBg from '@/components/WarmAmbientBg.vue'
import type { PatientSummary, PatientTrendBadge } from '@/types/patient'

const router = useRouter()

const SESSION_KEY = 'woundai_h2_form_draft'

const activeTab = ref<'lama' | 'baru'>('lama')
const tabLamaBtn = ref<HTMLButtonElement | null>(null)
const tabBaruBtn = ref<HTMLButtonElement | null>(null)
const panelAnimKey = ref(0)

const patients = ref<PatientSummary[]>([])
const isLoading = ref(true)
const loadError = ref('')
const formServerError = ref('')
const searchQuery = ref('')
const searchInput = ref<HTMLInputElement | null>(null)
const isSubmitting = ref(false)

const QUICK_LOKASI_CHIPS = [
  'Telapak kaki kanan',
  'Telapak kaki kiri',
  'Punggung kaki kanan',
  'Tungkai bawah kanan',
]

// Form state
const rm = ref('')
const rmTouched = ref(false)
const nama = ref('')
const usia = ref<string>('')
const jk = ref('')
const lokasi = ref('')
const consent = ref(false)

// Validation error messages
const rmErr = ref('')
const usiaErr = ref('')
const consentErr = ref('')

// Form element refs for focus management
const rmInput = ref<HTMLInputElement | null>(null)
const usiaInput = ref<HTMLInputElement | null>(null)
const consentInput = ref<HTMLInputElement | null>(null)

const LOKASI_OPTIONS = [
  'Telapak kaki kanan',
  'Telapak kaki kiri',
  'Punggung kaki kanan',
  'Punggung kaki kiri',
  'Tungkai bawah kanan',
  'Tungkai bawah kiri',
]

type TrendFilter = 'all' | 'meningkat' | 'stabil' | 'menurun'

const activeTrendFilter = ref<TrendFilter>('all')

const TREND_FILTER_OPTIONS: ReadonlyArray<{
  value: TrendFilter
  label: string
  dotClass?: string
}> = [
  { value: 'all', label: 'Semua' },
  { value: 'meningkat', label: 'Membesar', dotClass: 'warn' },
  { value: 'stabil', label: 'Stabil', dotClass: 'neutral' },
  { value: 'menurun', label: 'Mengecil', dotClass: 'good' },
]

function norm(s: string | null | undefined): string {
  if (!s) return ''
  return s.toLowerCase().replace(/\./g, '').replace(/\s+/g, ' ').trim()
}

function normCode(s: string | null | undefined): string {
  if (!s) return ''
  return s.toLowerCase().replace(/[.\-_\s]+/g, '')
}

const filteredPatients = computed(() => {
  const term = norm(searchQuery.value)
  const termCode = normCode(searchQuery.value)
  return patients.value.filter((p) => {
    if (activeTrendFilter.value !== 'all' && p.status !== activeTrendFilter.value) {
      return false
    }
    if (!term) return true
    return [p.id, p.nama, p.lokasi].some(
      (val) => norm(val).includes(term) || (termCode.length > 0 && normCode(val).includes(termCode)),
    )
  })
})

const countText = computed(() => {
  if (isLoading.value) return 'Memuat daftar pasien...'
  if (loadError.value) return 'Daftar pasien belum dapat dimuat'
  const term = norm(searchQuery.value)
  const hasFilter = activeTrendFilter.value !== 'all'
  if (term || hasFilter) {
    const n = filteredPatients.value.length
    const base = `${n} dari ${patients.value.length} pasien`
    return term && n === 1 ? `${base} · tekan Enter untuk memilih` : base
  }
  return `${patients.value.length} pasien terdaftar`
})

function resetListFilters() {
  searchQuery.value = ''
  activeTrendFilter.value = 'all'
}

function selectQuickLokasi(loc: string) {
  lokasi.value = lokasi.value === loc ? '' : loc
}

function badgeClass(status: PatientTrendBadge): string {
  if (status === 'menurun') return 'good'
  if (status === 'meningkat') return 'warn'
  if (status === 'stabil') return 'neutral'
  return 'new'
}

function badgeText(p: PatientSummary): string {
  return formatPatientTrendBadge(p.status)
}

let isUnmounted = false
let draftTimer: ReturnType<typeof setTimeout> | null = null
let draftClearedOnSubmit = false

async function loadNextRmIfNeeded(force = false): Promise<string | null> {
  if (!force && (rmTouched.value || rm.value.trim())) return null
  try {
    const suggested = await fetchNextRmCode()
    if (force || (!rmTouched.value && !rm.value.trim())) {
      rm.value = suggested
    }
    return suggested
  } catch {
    return null
  }
}

function restoreDraft() {
  try {
    const raw = sessionStorage.getItem(SESSION_KEY)
    if (!raw) return
    const data = JSON.parse(raw) as Partial<{
      activeTab: 'lama' | 'baru'
      rm: string
      rmTouched: boolean
      nama: string
      usia: string | number
      jk: string
      lokasi: string
    }>
    if (data.activeTab === 'lama' || data.activeTab === 'baru') {
      activeTab.value = data.activeTab
    }
    if (typeof data.rm === 'string') rm.value = data.rm
    if (typeof data.rmTouched === 'boolean') rmTouched.value = data.rmTouched
    if (typeof data.nama === 'string') nama.value = data.nama
    if (typeof data.usia === 'string' || typeof data.usia === 'number') {
      usia.value = String(data.usia)
    }
    if (typeof data.jk === 'string') jk.value = data.jk
    if (typeof data.lokasi === 'string') lokasi.value = data.lokasi
    // Persetujuan sengaja tidak dipulihkan agar wajib dicentang ulang tiap kunjungan.
    consent.value = false
  } catch {
    // Abaikan draf sessionStorage yang tidak valid
  }
}

function saveDraft() {
  if (draftTimer) {
    clearTimeout(draftTimer)
    draftTimer = null
  }
  try {
    sessionStorage.setItem(
      SESSION_KEY,
      JSON.stringify({
        activeTab: activeTab.value,
        rm: rm.value,
        rmTouched: rmTouched.value,
        nama: nama.value,
        usia: usia.value,
        jk: jk.value,
        lokasi: lokasi.value,
      }),
    )
  } catch {
    // Abaikan kegagalan penyimpanan browser
  }
}

function scheduleSaveDraft() {
  if (draftClearedOnSubmit) return
  if (draftTimer) clearTimeout(draftTimer)
  draftTimer = setTimeout(saveDraft, 180)
}

function clearDraft() {
  draftClearedOnSubmit = true
  if (draftTimer) {
    clearTimeout(draftTimer)
    draftTimer = null
  }
  try {
    sessionStorage.removeItem(SESSION_KEY)
  } catch {
    // Abaikan kegagalan penyimpanan browser
  }
}

restoreDraft()
watch([activeTab, rm, rmTouched, nama, usia, jk, lokasi], scheduleSaveDraft)

function patientAttrs(p: PatientSummary): string[] {
  const items: string[] = []
  if (p.umur !== null && p.umur !== undefined) items.push(`${p.umur} tahun`)
  if (p.jk) items.push(p.jk)
  if (p.lokasi) items.push(p.lokasi)
  return items
}

function patientUploadUrl(id: string): string {
  return `/pemeriksaan/${encodeURIComponent(id)}/unggah`
}

function patientHistoryUrl(id: string): string {
  return `/pasien/${encodeURIComponent(id)}`
}

const RM_PATTERN = /^[A-Za-z0-9][A-Za-z0-9\-_]{2,19}$/

// Empty state shortcut: carry an RM-shaped search term into the new-patient form.
async function goToRegister() {
  const term = searchQuery.value.trim()
  if (RM_PATTERN.test(term) && !rm.value) {
    rm.value = term.toUpperCase()
    rmTouched.value = true
  }
  await selectTab('baru')
  await nextTick()
  rmInput.value?.focus()
}

function handleCardSpaceKey(e: KeyboardEvent, id: string) {
  if (e.key === ' ') {
    e.preventDefault()
    router.push(patientUploadUrl(id))
  }
}

function clearSearch() {
  searchQuery.value = ''
  searchInput.value?.focus()
}

function handleSearchKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape' && searchQuery.value) {
    searchQuery.value = ''
  } else if (e.key === 'Enter' && searchQuery.value.trim() && filteredPatients.value.length === 1) {
    e.preventDefault()
    router.push(patientUploadUrl(filteredPatients.value[0].id))
  }
}

async function selectTab(tab: 'lama' | 'baru', focusBtn = false) {
  activeTab.value = tab
  panelAnimKey.value++
  await nextTick()
  updateIndicator()
  if (focusBtn) {
    if (tab === 'lama') tabLamaBtn.value?.focus()
    else tabBaruBtn.value?.focus()
  }
  if (tab === 'baru') {
    await loadNextRmIfNeeded()
  }
}

// Sliding tab pill thumb: follows the active tab smoothly.
const indicatorStyle = ref<Record<string, string>>({ opacity: '0' })

function updateIndicator() {
  const btn = activeTab.value === 'lama' ? tabLamaBtn.value : tabBaruBtn.value
  if (!btn) return
  indicatorStyle.value = {
    opacity: '1',
    width: `${btn.offsetWidth}px`,
    transform: `translateX(${btn.offsetLeft}px)`,
  }
}

function handleTabKeydown(e: KeyboardEvent, current: 'lama' | 'baru') {
  if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
    e.preventDefault()
    const next = current === 'lama' ? 'baru' : 'lama'
    selectTab(next, true)
  } else if (e.key === 'Home') {
    e.preventDefault()
    selectTab('lama', true)
  } else if (e.key === 'End') {
    e.preventDefault()
    selectTab('baru', true)
  }
}

function validRM(): boolean {
  const v = rm.value.trim()
  if (!v) {
    rmErr.value = 'Nomor rekam medis wajib diisi.'
    return false
  }
  if (!/^[A-Za-z0-9][A-Za-z0-9\-_]{2,19}$/.test(v)) {
    rmErr.value = 'Gunakan huruf, angka, tanda hubung, atau garis bawah (3 sampai 20 karakter), contoh: RM-0031.'
    return false
  }
  if (patients.value.some((p) => p.id.toLowerCase() === v.toLowerCase())) {
    rmErr.value = 'Nomor RM ini sudah terdaftar. Pilih dari tab Pasien Lama.'
    return false
  }
  rmErr.value = ''
  return true
}

function validUsia(): boolean {
  const raw = String(usia.value ?? '').trim()
  if (raw === '') {
    usiaErr.value = ''
    return true
  }
  const n = Number(raw)
  if (!Number.isInteger(n) || n < 0 || n > 120) {
    usiaErr.value = 'Masukkan usia antara 0 dan 120 tahun.'
    return false
  }
  usiaErr.value = ''
  return true
}

function validConsent(): boolean {
  if (!consent.value) {
    consentErr.value = 'Centang persetujuan dokumentasi foto terlebih dahulu.'
    return false
  }
  consentErr.value = ''
  return true
}

function onRmInput() {
  rmTouched.value = true
  if (rmErr.value) validRM()
}

function onConsentChange() {
  if (consent.value || consentErr.value) validConsent()
}

async function loadData() {
  isLoading.value = true
  loadError.value = ''

  try {
    patients.value = await fetchPatients()
    if (activeTab.value === 'baru') {
      await loadNextRmIfNeeded()
    }
  } catch (err) {
    patients.value = []
    loadError.value =
      err instanceof Error
        ? err.message
        : 'Gagal terhubung ke server backend. Data pasien tidak dapat ditampilkan.'
  } finally {
    isLoading.value = false
  }
}

async function handleSubmit() {
  if (isSubmitting.value) return
  formServerError.value = ''
  const a = validRM()
  const b = validUsia()
  const c = validConsent()

  if (!a) {
    rmInput.value?.focus()
    return
  }
  if (!b) {
    usiaInput.value?.focus()
    return
  }
  if (!c) {
    consentInput.value?.focus()
    return
  }

  const normalizedId = rm.value.trim().toUpperCase()
  const parsedAge = String(usia.value ?? '').trim() === '' ? null : Number(usia.value)

  isSubmitting.value = true
  try {
    const created = await createPatient({
      id: normalizedId,
      nama: nama.value.trim() || null,
      umur: parsedAge,
      jk: jk.value || null,
      lokasi: lokasi.value.trim() || null,
      consent: consent.value,
    })
    patients.value.push(created)
    clearDraft()
    await router.push(patientUploadUrl(created.id))
  } catch (err) {
    if (err instanceof ApiError && err.status === 409) {
      fetchPatients()
        .then((list) => {
          patients.value = list
        })
        .catch(() => {})
      const freshRm = await loadNextRmIfNeeded(true)
      if (freshRm && freshRm.toUpperCase() !== normalizedId) {
        rmTouched.value = false
        rmErr.value = ''
        formServerError.value = `Nomor RM ${normalizedId} sudah terdaftar. Nomor baru ${freshRm} telah diisi; silakan simpan atau ubah.`
      } else {
        rmErr.value = err.message
      }
      await nextTick()
      rmInput.value?.focus()
      return
    }
    if (err instanceof ApiError && err.status === 422) {
      const msgLower = err.message.toLowerCase()
      if (msgLower.includes('umur') || msgLower.includes('usia')) {
        usiaErr.value = err.message
        await nextTick()
        usiaInput.value?.focus()
      } else if (
        msgLower.includes('consent') ||
        msgLower.includes('persetujuan') ||
        msgLower.includes('setuju')
      ) {
        consentErr.value = err.message
        await nextTick()
        consentInput.value?.focus()
      } else if (msgLower.includes('rekam medis') || /\brm\b/i.test(err.message)) {
        rmErr.value = err.message
        await nextTick()
        rmInput.value?.focus()
      } else {
        formServerError.value = err.message
      }
      return
    }
    formServerError.value =
      err instanceof Error
        ? err.message
        : 'Gagal menyimpan data pasien karena server lokal tidak terjangkau.'
  } finally {
    isSubmitting.value = false
  }
}

onMounted(async () => {
  document.title = 'Pilih Pasien · WoundAI'
  window.addEventListener('resize', updateIndicator)
  updateIndicator()
  if (typeof document !== 'undefined' && 'fonts' in document && document.fonts?.ready) {
    void document.fonts.ready.then(() => {
      if (!isUnmounted) updateIndicator()
    })
  }
  await loadData()
  // Desktop only: the clinician can start typing immediately. Skipped on touch to avoid popping the keyboard.
  if (
    activeTab.value === 'lama' &&
    !loadError.value &&
    window.matchMedia('(pointer: fine)').matches
  ) {
    await nextTick()
    searchInput.value?.focus()
  }
})

onBeforeUnmount(() => {
  isUnmounted = true
  window.removeEventListener('resize', updateIndicator)
  if (draftTimer !== null && !draftClearedOnSubmit) {
    saveDraft()
  }
})
</script>

<template>
  <div class="h2-page">
    <WarmAmbientBg variant="workspace" />
    <a class="skip-link" href="#main-content">Lewati ke konten utama</a>

    <main id="main-content" class="main-container">
      <div class="header-bar">
        <div class="page-head">
          <span class="k-accent-bar" aria-hidden="true"></span>
          <h1>Pilih Pasien</h1>
        </div>

        <div class="tabs" role="tablist" aria-label="Jenis pasien">
          <button
            id="tab-lama"
            ref="tabLamaBtn"
            class="tab"
            role="tab"
            type="button"
            aria-controls="panel-lama"
            :aria-selected="activeTab === 'lama'"
            :tabindex="activeTab === 'lama' ? 0 : -1"
            @click="selectTab('lama')"
            @keydown="handleTabKeydown($event, 'lama')"
          >
            <svg
              class="tab-ic"
              viewBox="0 0 18 18"
              fill="none"
              stroke="currentColor"
              stroke-width="1.75"
              stroke-linecap="round"
              stroke-linejoin="round"
              aria-hidden="true"
            >
              <rect x="2.5" y="3" width="13" height="12" rx="2.5" />
              <path d="M6 7h6M6 10.5h4" />
            </svg>
            Pasien Lama
          </button>
          <button
            id="tab-baru"
            ref="tabBaruBtn"
            class="tab"
            role="tab"
            type="button"
            aria-controls="panel-baru"
            :aria-selected="activeTab === 'baru'"
            :tabindex="activeTab === 'baru' ? 0 : -1"
            @click="selectTab('baru')"
            @keydown="handleTabKeydown($event, 'baru')"
          >
            <svg
              class="tab-ic"
              viewBox="0 0 18 18"
              fill="none"
              stroke="currentColor"
              stroke-width="1.75"
              stroke-linecap="round"
              stroke-linejoin="round"
              aria-hidden="true"
            >
              <circle cx="7.5" cy="6.2" r="2.7" />
              <path d="M2.8 14.5c0-2.3 2.1-4 4.7-4s4.7 1.7 4.7 4M14 6.5v4M12 8.5h4" />
            </svg>
            Pasien Baru
          </button>
          <span class="tab-indicator" :style="indicatorStyle" aria-hidden="true"></span>
        </div>
      </div>

      <!-- Error Banner when Backend is Unreachable (No Offline Demo Fallback) -->
      <div v-if="loadError" class="error-banner" role="alert">
        <div class="error-banner-body">
          <strong>Koneksi Server Lokal Gagal</strong>
          <p>{{ loadError }}</p>
        </div>
        <button class="btn btn-retry" type="button" @click="loadData">Muat Ulang</button>
      </div>

      <!-- TAB 1: PASIEN LAMA -->
      <section
        id="panel-lama"
        :key="`lama-${panelAnimKey}`"
        class="panel enter"
        role="tabpanel"
        aria-labelledby="tab-lama"
        :hidden="activeTab !== 'lama'"
      >
        <div class="search">
          <label class="sr" for="q">Cari pasien</label>
          <svg
            viewBox="0 0 20 20"
            fill="none"
            stroke="currentColor"
            stroke-width="1.8"
            stroke-linecap="round"
            aria-hidden="true"
          >
            <circle cx="9" cy="9" r="6" />
            <path d="m14 14 4 4" />
          </svg>
          <input
            id="q"
            ref="searchInput"
            v-model="searchQuery"
            type="search"
            placeholder="Cari RM, nama, atau lokasi..."
            autocomplete="off"
            :disabled="Boolean(loadError)"
            @keydown="handleSearchKeydown"
          />
          <button
            id="clear"
            class="clear"
            :class="{ show: searchQuery.length > 0 }"
            type="button"
            aria-label="Hapus pencarian"
            @click="clearSearch"
          >
            <svg
              viewBox="0 0 16 16"
              fill="none"
              stroke="currentColor"
              stroke-width="1.8"
              stroke-linecap="round"
              aria-hidden="true"
            >
              <path d="m4 4 8 8M12 4l-8 8" />
            </svg>
          </button>
        </div>

        <div class="list-toolbar">
          <p id="count" class="count" role="status" aria-live="polite">{{ countText }}</p>
          <div
            v-if="!loadError"
            class="trend-filters"
            role="group"
            aria-label="Filter status perkembangan luka"
          >
            <button
              v-for="opt in TREND_FILTER_OPTIONS"
              :key="opt.value"
              :id="`filter-${opt.value}`"
              type="button"
              class="trend-filter-pill"
              :class="{ 'is-active': activeTrendFilter === opt.value }"
              :aria-pressed="activeTrendFilter === opt.value"
              @click="activeTrendFilter = opt.value"
            >
              <span v-if="opt.dotClass" class="tf-dot" :class="opt.dotClass" aria-hidden="true"></span>
              <span>{{ opt.label }}</span>
            </button>
          </div>
        </div>

        <!-- Skeleton Placeholder Cards during Initial Load (Prevents Layout Shift) -->
        <ul v-if="isLoading" class="list" aria-hidden="true">
          <li v-for="n in 3" :key="`skel-${n}`" class="card skeleton-card">
            <div class="card-main">
              <div class="rm-line">
                <span class="skel-line skel-rm"></span>
                <span class="skel-line skel-name"></span>
                <span class="skel-pill skel-badge"></span>
              </div>
              <div class="skel-line skel-attrs"></div>
            </div>
            <span class="skel-btn"></span>
          </li>
        </ul>

        <!-- Loaded Patient List -->
        <ul v-else-if="!loadError" id="list" class="list">
          <li
            v-for="(p, idx) in filteredPatients"
            :key="p.id"
            class="card"
            :class="`trend-${badgeClass(p.status)}`"
            :style="{ '--i': Math.min(idx, 6) }"
          >
            <span class="trend-bar" :class="badgeClass(p.status)" aria-hidden="true"></span>

            <div class="card-main">
              <div class="rm-line">
                <span class="rm">{{ p.id }}</span>
                <span v-if="p.nama" class="nama">{{ p.nama }}</span>

                <span class="badge" :class="badgeClass(p.status)" :title="badgeText(p)">
                  <svg
                    v-if="p.status === 'menurun'"
                    viewBox="0 0 16 16"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="1.9"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                    aria-hidden="true"
                  >
                    <path d="M8 3v10M4 9l4 4 4-4" />
                  </svg>
                  <svg
                    v-else-if="p.status === 'meningkat'"
                    viewBox="0 0 16 16"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="1.9"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                    aria-hidden="true"
                  >
                    <path d="M8 13V3M4 7l4-4 4 4" />
                  </svg>
                  <svg
                    v-else-if="p.status === 'stabil'"
                    viewBox="0 0 16 16"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="1.9"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                    aria-hidden="true"
                  >
                    <path d="M3 8h10M9 4l4 4-4 4" />
                  </svg>
                  <svg
                    v-else
                    viewBox="0 0 16 16"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="1.9"
                    aria-hidden="true"
                  >
                    <circle cx="8" cy="8" r="3.5" />
                  </svg>
                  {{ badgeText(p) }}
                </span>
              </div>

              <div class="sub-line">
                <span v-if="patientAttrs(p).length > 0" class="attrs">
                  <span v-for="(attr, aIdx) in patientAttrs(p)" :key="aIdx">{{ attr }}</span>
                </span>
                <span v-if="patientAttrs(p).length > 0" class="sub-sep" aria-hidden="true">·</span>
                <span class="history">
                  <strong>{{ p.n }} kunjungan</strong> ({{ p.terakhir }})
                </span>
              </div>
            </div>

            <div class="card-actions">
              <RouterLink
                class="btn-secondary card-history-btn"
                :to="patientHistoryUrl(p.id)"
                :aria-label="`Lihat riwayat pasien ${p.id}`"
              >
                Riwayat
              </RouterLink>
              <RouterLink
                class="btn card-primary-btn"
                :to="patientUploadUrl(p.id)"
                :aria-label="`Pilih pasien ${p.id}${p.nama ? ', ' + p.nama : ''}, ${p.n} kunjungan, ${badgeText(p)}`"
                @keydown="handleCardSpaceKey($event, p.id)"
              >
                <span class="primary-label">Pilih</span>
                <span class="arrow" aria-hidden="true">→</span>
              </RouterLink>
            </div>
          </li>
        </ul>

        <div
          id="empty"
          class="empty"
          :hidden="isLoading || Boolean(loadError) || filteredPatients.length > 0"
        >
          <p v-if="searchQuery.trim() && activeTrendFilter !== 'all'">
            Tidak ada pasien dengan status tersebut yang cocok dengan
            <strong>{{ searchQuery.trim() }}</strong>.
          </p>
          <p v-else-if="searchQuery.trim()">
            Tidak ada pasien yang cocok dengan <strong>{{ searchQuery.trim() }}</strong>.
          </p>
          <p v-else-if="activeTrendFilter !== 'all'">
            Tidak ada pasien dengan status tren tersebut.
          </p>
          <p v-else>Belum ada pasien terdaftar.</p>
          <div class="empty-actions">
            <button
              v-if="activeTrendFilter !== 'all' || searchQuery.trim()"
              id="btn-reset-filters"
              class="btn-secondary"
              type="button"
              @click="resetListFilters"
            >
              Tampilkan semua pasien
            </button>
            <button class="btn-secondary" type="button" @click="goToRegister">
              Daftarkan sebagai pasien baru
            </button>
          </div>
        </div>
      </section>

      <!-- TAB 2: PASIEN BARU -->
      <section
        id="panel-baru"
        :key="`baru-${panelAnimKey}`"
        class="panel enter"
        role="tabpanel"
        aria-labelledby="tab-baru"
        :hidden="activeTab !== 'baru'"
      >
        <div v-if="formServerError" class="error-banner" role="alert">
          <div class="error-banner-body">
            <strong>Gagal Menyimpan Pasien</strong>
            <p>{{ formServerError }}</p>
          </div>
        </div>

        <form id="form" novalidate @submit.prevent="handleSubmit">
          <div class="field field-rm-hero">
            <div class="label-row">
              <label for="rm">
                Nomor Rekam Medis <span class="req" aria-hidden="true">*</span>
                <span class="sr">(wajib)</span>
              </label>
              <span class="rm-auto-tag" aria-hidden="true">Otomatis · Bisa diubah</span>
            </div>
            <input
              id="rm"
              ref="rmInput"
              v-model="rm"
              class="control rm-input"
              name="rm"
              type="text"
              placeholder="RM-XXXX"
              autocomplete="off"
              required
              :aria-invalid="Boolean(rmErr)"
              aria-describedby="rm-hint rm-err"
              @blur="validRM"
              @input="onRmInput"
            />
            <p id="rm-hint" class="hint">Dibuat otomatis dari urutan terakhir, tetap bisa diedit manual.</p>
            <p id="rm-err" class="err" :hidden="!rmErr">{{ rmErr }}</p>
          </div>

          <div class="opt-section-head">
            <div class="opt-title-row">
              <h2>Data tambahan</h2>
              <span class="opt-pill" aria-hidden="true">Opsional</span>
            </div>
            <p class="opt">Boleh dikosongkan bila belum tersedia saat pemeriksaan.</p>
          </div>

          <div class="field">
            <label for="nama">Inisial Nama</label>
            <input
              id="nama"
              v-model="nama"
              class="control"
              name="nama"
              type="text"
              maxlength="100"
              placeholder="Contoh: Tn. S"
              autocomplete="off"
              aria-describedby="nama-hint"
            />
            <p id="nama-hint" class="hint">Cukup inisial demi menjaga privasi pasien.</p>
          </div>

          <div class="row">
            <div class="field">
              <label for="usia">Usia (tahun)</label>
              <div class="input-wrap">
                <input
                  id="usia"
                  ref="usiaInput"
                  v-model="usia"
                  class="control has-unit"
                  name="usia"
                  type="number"
                  inputmode="numeric"
                  placeholder="0–120"
                  min="0"
                  max="120"
                  :aria-invalid="Boolean(usiaErr)"
                  aria-describedby="usia-err"
                  @input="validUsia"
                />
                <span class="input-unit" aria-hidden="true">thn</span>
              </div>
              <p id="usia-err" class="err" :hidden="!usiaErr">{{ usiaErr }}</p>
            </div>

            <div class="field">
              <label for="jk">Jenis Kelamin</label>
              <div class="input-wrap">
                <select id="jk" v-model="jk" class="control select-control" name="jk">
                  <option value="">Pilih Jenis Kelamin</option>
                  <option value="Laki-laki">Laki-laki</option>
                  <option value="Perempuan">Perempuan</option>
                </select>
                <svg
                  class="select-chev"
                  viewBox="0 0 16 16"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="1.8"
                  stroke-linecap="round"
                  stroke-linejoin="round"
                  aria-hidden="true"
                >
                  <path d="m4.5 6.5 3.5 3.5 3.5-3.5" />
                </svg>
              </div>
            </div>
          </div>

          <div class="field field-lokasi">
            <label for="lokasi">Lokasi Ulkus</label>
            <input
              id="lokasi"
              v-model="lokasi"
              class="control"
              name="lokasi"
              type="text"
              maxlength="120"
              list="lokasi-list"
              placeholder="Contoh: Telapak kaki kanan"
              autocomplete="off"
            />
            <datalist id="lokasi-list">
              <option v-for="loc in LOKASI_OPTIONS" :key="loc" :value="loc" />
            </datalist>

            <div class="lokasi-chips" role="group" aria-label="Pilihan cepat lokasi ulkus">
              <button
                v-for="chip in QUICK_LOKASI_CHIPS"
                :key="chip"
                type="button"
                class="lokasi-chip"
                :class="{ 'is-active': lokasi === chip }"
                :aria-pressed="lokasi === chip"
                @click="selectQuickLokasi(chip)"
              >
                {{ chip }}
              </button>
            </div>
          </div>

          <div
            id="consent-box"
            class="consent"
            :class="{ invalid: Boolean(consentErr), 'is-checked': consent }"
          >
            <label class="consent-label" for="consent">
              <input
                id="consent"
                ref="consentInput"
                v-model="consent"
                type="checkbox"
                name="consent"
                required
                :aria-invalid="Boolean(consentErr)"
                aria-describedby="consent-err"
                @change="onConsentChange"
              />
              <span class="consent-copy">
                Pasien sudah setuju fotonya didokumentasikan
                <span class="req" aria-hidden="true">*</span>
                <span class="sr">(wajib)</span>
              </span>
            </label>
            <p id="consent-err" class="err" role="alert" :hidden="!consentErr">{{ consentErr }}</p>
          </div>

          <div class="form-actions">
            <p class="note">Setelah disimpan, Anda akan diarahkan ke halaman unggah foto.</p>
            <button id="submit-btn" class="btn" type="submit" :disabled="isSubmitting">
              <template v-if="isSubmitting">Menyimpan...</template>
              <template v-else>
                Simpan dan Lanjut <span class="arrow" aria-hidden="true">→</span>
              </template>
            </button>
          </div>
        </form>
      </section>
    </main>
  </div>
</template>

<style scoped>
/* Palet Warm Linen & Sage Clinic — H2 Pilih Pasien */
.h2-page {
  --bg: #faf7f2;
  --band: #f2ece2;
  --surface: #ffffff;
  --navy: #243b35;
  --navy-hover: #1c2f2a;
  --teal: #2e5e54;
  --teal-hover: #244c44;
  --teal-soft: #ebf2ee;
  --border: #e5ddd0;
  --border-strong: #cec3b2;
  --border-control: #7a7165;
  --text: #23211e;
  --text-2: #4e4942;
  --text-muted: #6e685f;
  --sans: 'Poppins', Inter, system-ui, sans-serif;

  --h2-lime-bar: #c27d52;

  position: relative;
  min-height: 100dvh;
  background: #faf7f2;
  color: var(--text);
  font-family: var(--sans);
  font-size: var(--fs-md);
  line-height: 1.5;
}

a {
  color: inherit;
  text-decoration: none;
}

h1,
h2,
h3,
p {
  margin: 0;
}

:focus-visible {
  outline: 2px solid var(--teal);
  outline-offset: 2px;
  border-radius: 3px;
}

.skip-link {
  position: fixed;
  left: 16px;
  top: -120px;
  z-index: 100;
  background: var(--navy);
  color: #fff;
  display: inline-flex;
  align-items: center;
  min-height: 44px;
  padding: 0 16px;
  font-size: 14px;
  font-weight: 600;
  border-radius: var(--radius);
  transition: top var(--dur);
}

.skip-link:focus {
  top: 10px;
}

/* Page */
.main-container {
  position: relative;
  z-index: 1;
  max-width: 780px;
  margin: 0 auto;
  padding: 28px 24px 56px;
}

.header-bar {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}

.page-head {
  width: fit-content;
}

.k-accent-bar {
  display: inline-block;
  width: 32px;
  height: 3px;
  border-radius: 2px;
  background: var(--h2-lime-bar);
  margin-bottom: 8px;
}

.page-head h1 {
  font-size: 28px;
  line-height: 1.22;
  font-weight: 700;
  letter-spacing: -0.025em;
  color: var(--navy);
}

/* Error Banner (border seragam tanpa side-stripe) */
.error-banner {
  margin-top: 20px;
  margin-bottom: 16px;
  padding: 16px 18px;
  background: var(--error-soft);
  border: 1px solid var(--error-border);
  border-radius: 16px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}

.error-banner-body strong {
  display: block;
  color: var(--error);
  font-size: 14px;
  font-weight: 600;
}

.error-banner-body p {
  margin-top: 4px;
  color: var(--error);
  font-size: 13.5px;
}

.btn-retry {
  background: var(--error) !important;
  min-height: 44px !important;
  padding: 0 16px !important;
  font-size: 13px !important;
  border-radius: 999px !important;
}

/* iPhone-style Frosted Glass Segmented Control Tabs */
.tabs {
  position: relative;
  display: inline-grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 4px;
  padding: 4px;
  border: 0;
  border-radius: 999px;
  background: #f2ece2;
  border: 1px solid var(--border);
  box-shadow: none;
  max-width: 100%;
}

.tab-indicator {
  position: absolute;
  top: 4px;
  bottom: 4px;
  left: 0;
  height: auto;
  background: #ffffff;
  border-radius: 999px;
  z-index: 0;
  box-shadow:
    0 1px 3px rgba(35, 33, 30, 0.08),
    0 0 0 1px #ddd4c5;
  transition:
    transform 280ms cubic-bezier(0.22, 1, 0.36, 1),
    width 280ms cubic-bezier(0.22, 1, 0.36, 1),
    opacity 150ms;
  pointer-events: none;
}

.tab {
  position: relative;
  z-index: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  font: inherit;
  font-size: 13.5px;
  font-weight: 500;
  color: var(--text-2);
  background: transparent;
  border: 0;
  border-radius: 999px;
  padding: 0 18px;
  margin-bottom: 0;
  min-height: 44px;
  white-space: nowrap;
  cursor: pointer;
  transition: color var(--dur);
}

.tab-ic {
  width: 16px;
  height: 16px;
  flex: none;
  opacity: 0.72;
  transition:
    color var(--dur),
    opacity var(--dur);
}

.tab:hover {
  color: var(--navy);
}

.tab[aria-selected='true'] {
  color: var(--navy);
  font-weight: 600;
}

.tab[aria-selected='true'] .tab-ic {
  color: var(--teal);
  opacity: 1;
}

.panel {
  padding-top: 20px;
}

.panel[hidden] {
  display: none;
}

.panel.enter {
  animation: fade var(--dur) ease both;
}

@keyframes fade {
  from {
    opacity: 0;
    transform: translateY(6px);
  }
  to {
    opacity: 1;
    transform: none;
  }
}

/* iPhone Spotlight-Style Frosted Search (WCAG 1.4.11 Non-Text Contrast >= 3.0:1 via --border-control) */
.search {
  position: relative;
}

.search > svg {
  position: absolute;
  left: 16px;
  top: 50%;
  transform: translateY(-50%);
  width: 18px;
  height: 18px;
  color: var(--teal);
  pointer-events: none;
  z-index: 1;
}

.search input {
  width: 100%;
  height: 50px;
  padding: 0 46px 0 44px;
  font: inherit;
  font-size: 14px;
  color: var(--text);
  background: #ffffff;
  border: 1px solid var(--border-control);
  border-radius: 14px;
  box-shadow: 0 2px 8px -4px rgba(35, 33, 30, 0.08);
  transition:
    background-color var(--dur),
    border-color var(--dur),
    box-shadow var(--dur);
}

.search input::placeholder {
  color: var(--text-muted);
}

.search input::-webkit-search-cancel-button {
  display: none;
}

.clear {
  position: absolute;
  right: 4px;
  top: 50%;
  transform: translateY(-50%);
  width: 44px;
  height: 44px;
  border: 0;
  background: none;
  border-radius: 12px;
  color: var(--text-muted);
  cursor: pointer;
  display: none;
  place-items: center;
  z-index: 1;
}

.clear.show {
  display: grid;
}

.clear:hover {
  background: var(--teal-soft);
  color: var(--navy);
}

.clear svg {
  width: 16px;
  height: 16px;
}

.list-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px 14px;
  flex-wrap: wrap;
  margin: 12px 2px 10px;
}

.count {
  margin: 0;
  font-size: 13px;
  color: var(--text-muted);
}

.trend-filters {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.trend-filter-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 38px;
  padding: 0 13px;
  border-radius: 999px;
  border: 0;
  background: #ffffff;
  border: 1px solid var(--border);
  color: var(--text-2);
  font: inherit;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
  transition: background-color 160ms, color 160ms;
}

.trend-filter-pill:hover {
  background: #ffffff;
  color: var(--navy);
}

.trend-filter-pill.is-active {
  background: var(--navy);
  color: #ffffff;
  box-shadow: 0 4px 10px -6px rgba(36, 59, 53, 0.35);
}

.tf-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  flex: none;
}

.tf-dot.warn {
  background: #b86b2b;
}

.tf-dot.neutral {
  background: #7a7165;
}

.tf-dot.good {
  background: #2e5e54;
}

.trend-filter-pill.is-active .tf-dot.warn {
  background: #e9b976;
}

.trend-filter-pill.is-active .tf-dot.neutral {
  background: #d6cfc3;
}

.trend-filter-pill.is-active .tf-dot.good {
  background: #9ec5b8;
}

/* Clean Minimalist 2-Line Clinical Patient Cards */
.list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 10px;
}

.card {
  position: relative;
  cursor: pointer;
  min-height: 78px;
  background: #ffffff;
  border: 1px solid var(--border);
  border-radius: 16px;
  box-shadow: 0 4px 14px -8px rgba(35, 33, 30, 0.08);
  padding: 15px 18px 15px 22px;
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  grid-template-areas: 'main action';
  column-gap: 16px;
  align-items: center;
  transition:
    background-color var(--dur),
    box-shadow var(--dur),
    transform var(--dur) cubic-bezier(0.16, 1, 0.3, 1);
  -webkit-tap-highlight-color: rgba(46, 94, 84, 0.12);
}

.card:hover {
  transform: translateY(-1.5px);
  background: #ffffff;
  border-color: rgba(46, 94, 84, 0.35);
  box-shadow: 0 10px 24px -14px rgba(35, 33, 30, 0.14);
}

.card:active {
  transform: translateY(0);
  background: #ffffff;
}

/* Static vertical clinical status accent bar along left inner edge */
.trend-bar {
  position: absolute;
  left: 7px;
  top: 14px;
  bottom: 14px;
  width: 3.5px;
  border-radius: 999px;
  background: #d8cfc1;
}

.trend-bar.good {
  background: var(--teal);
}

.trend-bar.warn {
  background: #b86b2b;
}

.trend-bar.neutral {
  background: #8c8478;
}

/* Loaded cards settle in one after another (capped at 7 steps so long lists stay fast). */
.card:not(.skeleton-card) {
  animation: card-in 320ms cubic-bezier(0.2, 0, 0, 1) both;
  animation-delay: calc(var(--i, 0) * 45ms);
}

@keyframes card-in {
  from {
    opacity: 0;
    transform: translateY(6px);
  }
  to {
    opacity: 1;
    transform: none;
  }
}

.card:has(a:focus-visible) {
  outline: 2px solid var(--teal);
  outline-offset: 2px;
}

/* Skeleton Loader Cards */
.skeleton-card {
  cursor: default;
  pointer-events: none;
}

.skel-line,
.skel-pill,
.skel-btn {
  display: inline-block;
  border-radius: var(--radius-sm);
  background: linear-gradient(90deg, #ebe4d8 25%, #f5f0e7 50%, #ebe4d8 75%);
  background-size: 200% 100%;
  animation: shimmer 1.4s ease-in-out infinite;
}

.skel-badge {
  width: 132px;
  height: 22px;
  border-radius: 999px;
}

.skel-rm {
  width: 78px;
  height: 20px;
}

.skel-name {
  width: 60px;
  height: 18px;
}

.skel-attrs {
  display: block;
  margin-top: 8px;
  width: 260px;
  height: 14px;
}

.skel-btn {
  grid-area: action;
  justify-self: end;
  align-self: center;
  width: 96px;
  height: 44px;
  border-radius: 999px;
}

@keyframes shimmer {
  0% {
    background-position: 200% 0;
  }
  100% {
    background-position: -200% 0;
  }
}

.card-main {
  grid-area: main;
  min-width: 0;
}

.rm-line {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px 10px;
}

.rm {
  font-family: var(--mono);
  font-variant-numeric: tabular-nums;
  font-size: 15.5px;
  font-weight: 700;
  color: var(--navy);
  letter-spacing: 0.01em;
}

.nama {
  font-size: 16px;
  font-weight: 600;
  color: var(--text);
}

.nama::before {
  content: '·';
  margin-right: 8px;
  color: var(--border-control);
  font-weight: 400;
}

.sub-line {
  margin-top: 4px;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 2px 8px;
  font-size: 13.5px;
  color: var(--text-2);
}

.attrs span + span::before {
  content: '·';
  margin: 0 6px;
  color: var(--border-control);
}

.sub-sep {
  color: var(--border-control);
}

.history {
  color: var(--text-muted);
}

.history strong {
  color: var(--text-2);
  font-weight: 600;
}

.badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  line-height: 1.45;
  white-space: nowrap;
}

.badge svg {
  width: 12px;
  height: 12px;
  flex: none;
}

.badge.good {
  background: var(--green-soft);
  color: var(--green);
}

.badge.warn {
  background: var(--amber-soft);
  color: var(--amber);
}

.badge.neutral {
  background: var(--band);
  color: var(--navy);
}

.badge.new {
  background: var(--band);
  color: var(--text-2);
}

.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  min-height: 44px;
  padding: 0 18px;
  background: var(--teal);
  color: #ffffff;
  font: inherit;
  font-size: 13.5px;
  font-weight: 600;
  border: 0;
  border-radius: 999px;
  cursor: pointer;
  white-space: nowrap;
  transition:
    background-color var(--dur),
    color var(--dur),
    transform var(--dur) cubic-bezier(0.16, 1, 0.3, 1),
    box-shadow var(--dur);
}

.btn:hover {
  background: var(--teal-hover);
  transform: translateY(-1px);
  box-shadow: 0 8px 16px -8px rgba(46, 94, 84, 0.3);
}

.btn:disabled {
  opacity: 0.6;
  cursor: progress;
}

.card-actions {
  grid-area: action;
  justify-self: end;
  align-self: center;
  display: flex;
  gap: 6px;
  align-items: center;
  flex-wrap: nowrap;
}

/* Quiet ghost secondary button & soft-tinted primary button that fills on card hover */
.btn-secondary {
  position: relative;
  z-index: 2;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 44px;
  padding: 0 13px;
  background: transparent;
  color: var(--text-2);
  border: 0;
  border-radius: 999px;
  font-size: 13px;
  font-weight: 500;
  white-space: nowrap;
  transition:
    background-color var(--dur),
    color var(--dur);
}

.btn-secondary:hover {
  background: var(--teal-soft);
  color: var(--navy);
}

.card-primary-btn {
  background: var(--teal-soft);
  color: var(--teal-hover);
  padding: 0 16px;
}

.card-primary-btn::after {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: 18px;
  z-index: 1;
}

.card:hover .card-primary-btn,
.card-primary-btn:hover,
.card-primary-btn:focus-visible {
  background: var(--teal);
  color: #ffffff;
  box-shadow: 0 6px 14px -8px rgba(46, 94, 84, 0.3);
}

.card:hover .card-primary-btn .arrow {
  transform: translateX(3px);
}

.arrow {
  display: inline-block;
  transition: transform var(--dur);
}

.empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 14px;
  text-align: center;
  padding: 36px 16px;
  background: #ffffff;
  border: 1px dashed var(--border-control);
  border-radius: 18px;
  color: var(--text-2);
  font-size: 14px;
}

.empty[hidden] {
  display: none;
}

.empty-actions {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  justify-content: center;
}

.empty .btn-secondary {
  background: var(--teal-soft);
  color: var(--teal-hover);
  font-weight: 600;
  padding: 0 16px;
}

/* Form Tab 2: Frosted Glass Surface */
form {
  background: #ffffff;
  border: 1px solid var(--border);
  border-radius: 18px;
  box-shadow: 0 8px 24px -16px rgba(35, 33, 30, 0.1);
  padding: 26px 28px 28px;
}

.label-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 6px;
}

.label-row label {
  margin-bottom: 0;
}

.rm-auto-tag {
  display: inline-flex;
  align-items: center;
  padding: 2px 9px;
  border-radius: 999px;
  background: var(--teal-soft);
  color: var(--teal-hover);
  font-size: 12px;
  font-weight: 500;
}

.input-wrap {
  position: relative;
  display: flex;
  align-items: center;
}

.input-unit {
  position: absolute;
  right: 12px;
  font-size: 12.5px;
  font-weight: 500;
  color: var(--text-muted);
  pointer-events: none;
}

.select-chev {
  position: absolute;
  right: 14px;
  width: 16px;
  height: 16px;
  color: var(--text-2);
  pointer-events: none;
}

.opt-section-head {
  margin-top: 22px;
  padding-top: 18px;
  border-top: 1px solid var(--border);
  margin-bottom: 14px;
}

.opt-title-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.opt-section-head h2 {
  font-size: 14px;
  font-weight: 600;
  color: var(--navy);
  line-height: 1.3;
  margin: 0;
}

.opt-pill {
  display: inline-flex;
  align-items: center;
  padding: 1px 8px;
  border-radius: 999px;
  background: var(--band);
  color: var(--text-2);
  font-size: 12px;
  font-weight: 500;
}

.opt-section-head .opt {
  margin-top: 3px;
}

.opt-section-head + .field {
  margin-top: 0;
}

.field + .field {
  margin-top: 18px;
}

.field-lokasi {
  margin-top: 18px;
}

.lokasi-chips {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;
}

.lokasi-chip {
  display: inline-flex;
  align-items: center;
  min-height: 44px;
  padding: 0 13px;
  border: 0;
  border-radius: 999px;
  background: var(--band);
  color: var(--text-2);
  font: inherit;
  font-size: 12.5px;
  font-weight: 500;
  cursor: pointer;
  transition:
    background-color var(--dur),
    color var(--dur);
}

.lokasi-chip:hover {
  background: var(--teal-soft);
  color: var(--navy);
}

.lokasi-chip.is-active {
  background: var(--teal);
  color: #ffffff;
  font-weight: 600;
}

.row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
  margin-top: 18px;
}

.row .field + .field {
  margin-top: 0;
}

label {
  display: block;
  font-size: 14px;
  font-weight: 600;
  color: var(--text);
  margin-bottom: 6px;
}

.opt {
  font-weight: 400;
  color: var(--text-muted);
  font-size: 13px;
}

.req {
  color: var(--error);
}

/* Form inputs meet WCAG 1.4.11 Non-Text Contrast >= 3.0:1 via --border-control */
input.control,
select.control {
  width: 100%;
  height: 48px;
  padding: 0 14px;
  font: inherit;
  font-size: 14px;
  color: var(--text);
  background: #ffffff;
  border: 1px solid var(--border-control);
  border-radius: 12px;
  transition:
    background-color var(--dur),
    border-color var(--dur),
    box-shadow var(--dur);
}

input.control.has-unit {
  padding-right: 42px;
}

select.control.select-control {
  appearance: none;
  -webkit-appearance: none;
  padding-right: 36px;
}

.rm-input {
  font-family: var(--mono);
  font-size: 15.5px;
  font-weight: 700;
  letter-spacing: 0.02em;
  color: var(--navy);
}

input.control:focus,
select.control:focus,
.search input:focus {
  outline: none;
  background: #ffffff;
  border-color: var(--teal);
  box-shadow: 0 0 0 3px rgba(46, 94, 84, 0.18);
}

input.control:focus-visible,
select.control:focus-visible,
.search input:focus-visible {
  outline: none;
}

.control[aria-invalid='true'] {
  border-color: var(--error);
}

.hint {
  margin-top: 6px;
  font-size: 13px;
  color: var(--text-muted);
}

.err {
  margin-top: 6px;
  font-size: 13px;
  color: var(--error);
  font-weight: 500;
}

.err[hidden] {
  display: none;
}

/* Informed consent (borderless interior surface — tanpa nested-card) */
.consent {
  margin-top: 22px;
  padding: 14px 16px;
  background: var(--teal-soft);
  border: 0;
  border-radius: 14px;
  transition: background-color var(--dur);
}

.consent.is-checked {
  background: #ddeae2;
}

.consent.invalid {
  background: var(--error-soft);
}

.consent-label {
  display: flex;
  gap: 12px;
  align-items: center;
  min-height: 44px;
  margin: 0;
  font-weight: 500;
  font-size: 14px;
  line-height: 1.45;
  cursor: pointer;
}

.consent-copy {
  flex: 1;
}

.consent-label input {
  flex: none;
  width: 22px;
  height: 22px;
  margin: 1px 0 0;
  accent-color: var(--teal);
  cursor: pointer;
}

.consent-label input:focus-visible {
  outline: 2px solid var(--teal);
  outline-offset: 2px;
}

.consent .err {
  margin-left: 34px;
}

.form-actions {
  margin-top: 24px;
  padding-top: 20px;
  border-top: 1px solid var(--border);
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
}

.form-actions .note {
  font-size: 13px;
  color: var(--text-muted);
  max-width: 340px;
}

.sr {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
}

@media (max-width: 640px) {
  .main-container {
    padding: 14px 16px 36px;
  }
  .header-bar {
    flex-direction: column;
    align-items: flex-start;
    gap: 10px;
  }
  .page-head h1 {
    font-size: 24px;
  }
  .tabs {
    display: grid;
    width: 100%;
  }
  .tab {
    padding: 0 12px;
  }
  .panel {
    padding-top: 14px;
  }
  .list-toolbar {
    margin: 8px 2px;
    gap: 8px;
  }
  .trend-filter-pill {
    min-height: 44px;
    padding: 0 12px;
  }
  .attrs span {
    white-space: normal;
    overflow-wrap: anywhere;
  }
  .sub-sep {
    display: none;
  }
  .list {
    gap: 10px;
  }
  .card {
    min-height: 0;
    padding: 14px 14px 12px 18px;
    border-radius: 16px;
    grid-template-columns: minmax(0, 1fr);
    grid-template-areas:
      'main'
      'action';
    row-gap: 10px;
    align-items: stretch;
  }
  .card:hover {
    transform: none;
  }
  .rm-line {
    gap: 4px 8px;
  }
  .rm {
    font-size: 14.5px;
  }
  .nama {
    font-size: 14.5px;
  }
  .badge {
    padding: 2px 8px;
    font-size: 12px;
  }
  .sub-line {
    margin-top: 4px;
    flex-direction: column;
    align-items: flex-start;
    font-size: 12.5px;
    gap: 3px;
  }
  .card-actions {
    width: 100%;
    justify-self: stretch;
    justify-content: space-between;
    gap: 8px;
    padding-top: 8px;
    border-top: 1px solid #f0eae0;
  }
  .card-history-btn {
    min-width: 44px;
    min-height: 38px;
    padding: 0 12px;
    font-size: 13px;
  }
  .btn.card-primary-btn {
    width: auto;
    min-width: 44px;
    min-height: 38px;
    padding: 0 14px;
    font-size: 13px;
  }
  .card-primary-btn .primary-label {
    position: static;
    width: auto;
    height: auto;
    overflow: visible;
    clip: auto;
    white-space: nowrap;
  }
  .rm-auto-tag {
    white-space: nowrap;
  }
  .opt-section-head {
    margin-top: 14px;
    padding-top: 12px;
    margin-bottom: 10px;
  }
  .field + .field,
  .field-lokasi,
  .row {
    margin-top: 12px;
  }
  .row {
    grid-template-columns: 108px minmax(0, 1fr);
    gap: 10px;
  }
  .row .field + .field {
    margin-top: 0;
  }
  form {
    padding: 16px;
    border-radius: 18px;
  }
  .consent {
    margin-top: 14px;
    padding: 12px;
  }
  .form-actions {
    margin-top: 14px;
    padding-top: 14px;
    gap: 10px;
    flex-direction: column;
    align-items: stretch;
  }
  .form-actions .btn {
    width: 100%;
  }
}

@media (prefers-reduced-motion: reduce) {
  *,
  *::before,
  *::after {
    animation: none !important;
    transition: none !important;
  }
}
</style>
