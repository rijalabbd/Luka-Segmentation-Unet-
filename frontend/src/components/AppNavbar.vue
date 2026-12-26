<script setup lang="ts">
import '@/assets/app_navbar.css'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch, type ComponentPublicInstance } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { fetchPatients } from '@/api/patients'
import { useClinicalContext } from '@/composables/useClinicalContext'
import { useServerHealth } from '@/composables/useServerHealth'
import type { PatientSummary } from '@/types/patient'

const route = useRoute()
const router = useRouter()

const { serverOnline, healthLabel, healthInfo, isChecking, ensureServerHealth } = useServerHealth()
const { clinicalContext, clearClinicalContext } = useClinicalContext()

const isScrolled = ref(false)
const statusOpen = ref(false)
const statusWrapRef = ref<HTMLElement | null>(null)

const topnavRef = ref<HTMLElement | null>(null)
const homeLinkRef = ref<ComponentPublicInstance | HTMLElement | null>(null)
const examLinkRef = ref<ComponentPublicInstance | HTMLElement | null>(null)
const sliderLeft = ref(0)
const sliderWidth = ref(0)
const sliderVisible = ref(false)

const quickSearchOpen = ref(false)
const quickSearchInputRef = ref<HTMLInputElement | null>(null)
const quickSearchQuery = ref('')
const quickPatients = ref<PatientSummary[]>([])
const quickLoading = ref(false)
const quickError = ref('')
const selectedIndex = ref(0)

const routeName = computed(() => String(route.name ?? ''))
const isBeranda = computed(() => routeName.value === 'beranda')
const isExamSection = computed(() =>
  ['pilih-pasien', 'unggah-foto', 'hasil-kunjungan', 'riwayat-pasien'].includes(routeName.value),
)
const showContextStrip = computed(() => isExamSection.value)

const currentStep = computed<1 | 2 | 3>(() => {
  if (routeName.value === 'unggah-foto') return 2
  if (routeName.value === 'hasil-kunjungan' || routeName.value === 'riwayat-pasien') return 3
  return 1
})

const stepperItems = [
  { step: 1 as const, label: 'Pilih Pasien' },
  { step: 2 as const, label: 'Foto Luka' },
  { step: 3 as const, label: 'Hasil & Riwayat' },
]

const sliderStyle = computed(() => ({
  transform: `translateX(${sliderLeft.value}px)`,
  width: `${sliderWidth.value}px`,
  opacity: sliderVisible.value ? '1' : '0',
}))

const filteredQuickPatients = computed(() => {
  const q = quickSearchQuery.value.trim().toLowerCase()
  const list = quickPatients.value
  if (!q) return list.slice(0, 8)
  return list
    .filter((p) => {
      const hay = `${p.id} ${p.nama ?? ''} ${p.lokasi ?? ''}`.toLowerCase()
      return hay.includes(q)
    })
    .slice(0, 8)
})

function resolveLinkEl(target: ComponentPublicInstance | HTMLElement | null): HTMLElement | null {
  if (!target) return null
  if (target instanceof HTMLElement) return target
  const el = (target as ComponentPublicInstance).$el
  return el instanceof HTMLElement ? el : null
}

function updateSlider() {
  if (typeof window === 'undefined') return
  const activeComp = isBeranda.value
    ? homeLinkRef.value
    : isExamSection.value
      ? examLinkRef.value
      : null
  const el = resolveLinkEl(activeComp)
  if (!el || !topnavRef.value) {
    sliderVisible.value = false
    return
  }
  const width = el.offsetWidth
  if (width <= 0) {
    sliderVisible.value = false
    return
  }
  sliderLeft.value = el.offsetLeft
  sliderWidth.value = width
  sliderVisible.value = true
}

function handleScroll() {
  if (typeof window === 'undefined' || !isBeranda.value) return
  const next = window.scrollY > 24
  if (isScrolled.value !== next) {
    isScrolled.value = next
  }
}

function handleDocClick(e: MouseEvent) {
  if (!statusOpen.value || !statusWrapRef.value) return
  if (e.target instanceof Node && !statusWrapRef.value.contains(e.target)) {
    statusOpen.value = false
  }
}

let quickFetchSeq = 0

async function openQuickSearch() {
  statusOpen.value = false
  quickSearchOpen.value = true
  quickSearchQuery.value = ''
  selectedIndex.value = 0
  quickError.value = ''
  await nextTick()
  quickSearchInputRef.value?.focus()

  const seq = ++quickFetchSeq
  const isInitialLoad = quickPatients.value.length === 0
  if (isInitialLoad) {
    quickLoading.value = true
  }
  try {
    const fresh = await fetchPatients()
    if (seq === quickFetchSeq) {
      quickPatients.value = fresh
    }
  } catch (err) {
    if (seq === quickFetchSeq && isInitialLoad) {
      quickError.value =
        err instanceof Error ? err.message : 'Daftar pasien belum dapat dimuat saat ini.'
    }
  } finally {
    if (seq === quickFetchSeq) {
      quickLoading.value = false
    }
  }
}

function closeQuickSearch() {
  quickSearchOpen.value = false
}

function navigateToPatient(patientId: string, dest: 'riwayat' | 'unggah') {
  closeQuickSearch()
  if (dest === 'unggah') {
    void router.push({ name: 'unggah-foto', params: { patientId } })
  } else {
    void router.push({ name: 'riwayat-pasien', params: { patientId } })
  }
}

function handleGlobalKeydown(e: KeyboardEvent) {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault()
    if (quickSearchOpen.value) {
      closeQuickSearch()
    } else {
      void openQuickSearch()
    }
    return
  }
  if (e.key === 'Escape') {
    if (quickSearchOpen.value) closeQuickSearch()
    if (statusOpen.value) statusOpen.value = false
  }
}

function handleQuickInputKeydown(e: KeyboardEvent) {
  const items = filteredQuickPatients.value
  if (e.key === 'ArrowDown') {
    e.preventDefault()
    if (items.length > 0) selectedIndex.value = (selectedIndex.value + 1) % items.length
  } else if (e.key === 'ArrowUp') {
    e.preventDefault()
    if (items.length > 0) selectedIndex.value = (selectedIndex.value - 1 + items.length) % items.length
  } else if (e.key === 'Enter') {
    const picked = items[selectedIndex.value]
    if (picked) {
      e.preventDefault()
      navigateToPatient(picked.id, 'riwayat')
    }
  }
}

watch(filteredQuickPatients, () => {
  selectedIndex.value = 0
})

watch(
  () => route.fullPath,
  async () => {
    statusOpen.value = false
    if (['beranda', 'pilih-pasien', 'not-found'].includes(routeName.value)) {
      clearClinicalContext()
    }
    await nextTick()
    updateSlider()
  },
)

onMounted(async () => {
  void ensureServerHealth()
  if (typeof window !== 'undefined') {
    handleScroll()
    window.addEventListener('scroll', handleScroll, { passive: true })
    window.addEventListener('resize', updateSlider, { passive: true })
    window.addEventListener('keydown', handleGlobalKeydown)
    document.addEventListener('click', handleDocClick)
  }
  await nextTick()
  updateSlider()
  if (typeof document !== 'undefined' && document.fonts?.ready) {
    void document.fonts.ready.then(() => updateSlider())
  }
})

onBeforeUnmount(() => {
  if (typeof window !== 'undefined') {
    window.removeEventListener('scroll', handleScroll)
    window.removeEventListener('resize', updateSlider)
    window.removeEventListener('keydown', handleGlobalKeydown)
    document.removeEventListener('click', handleDocClick)
  }
})
</script>

<template>
  <header
    class="nav-shell"
    :class="{
      'is-floating': isBeranda,
      'is-docked': !isBeranda,
      'is-scrolled': isScrolled,
    }"
  >
    <div class="nav-bar">
      <RouterLink class="nav-brand" to="/" aria-label="WoundAI, ke Beranda">
        <span class="nav-brand-mark" aria-hidden="true">
          <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
            <path d="M8 2.5v11M2.5 8h11" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" />
          </svg>
        </span>
        <span>
          <span class="nav-brand-name">WoundAI</span>
          <span class="nav-brand-sub">Pemantauan Ulkus Kusta</span>
        </span>
      </RouterLink>

      <nav ref="topnavRef" class="topnav" aria-label="Navigasi utama">
        <span class="nav-slider" :style="sliderStyle" aria-hidden="true"></span>
        <RouterLink
          ref="homeLinkRef"
          to="/"
          :aria-current="isBeranda ? 'page' : undefined"
        >
          Beranda
        </RouterLink>
        <RouterLink
          ref="examLinkRef"
          to="/pemeriksaan"
          :aria-current="isExamSection ? 'page' : undefined"
        >
          Pemeriksaan
        </RouterLink>
      </nav>

      <div class="nav-right">
        <button
          id="nav-quick-search-btn"
          type="button"
          class="nav-search-btn"
          aria-label="Cari pasien cepat (Ctrl+K)"
          @click="openQuickSearch"
        >
          <svg width="14" height="14" viewBox="0 0 16 16" fill="none" aria-hidden="true">
            <circle cx="7" cy="7" r="4.8" stroke="currentColor" stroke-width="1.6" />
            <path d="M10.8 10.8L14 14" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" />
          </svg>
          <span class="nav-search-label">Cari pasien</span>
          <kbd class="nav-kbd">Ctrl K</kbd>
        </button>

        <div ref="statusWrapRef" class="server-pill-wrap">
          <button
            type="button"
            class="server-pill"
            :class="{ online: serverOnline === true, offline: serverOnline === false }"
            aria-live="polite"
            :aria-expanded="statusOpen"
            @click="statusOpen = !statusOpen"
          >
            <span class="dot" aria-hidden="true"></span>
            <span class="server-text">{{ healthLabel }}</span>
          </button>

          <div v-if="statusOpen" class="server-popover" role="region" aria-label="Detail status layanan">
            <p class="server-popover-title">{{ healthLabel }}</p>
            <p class="server-popover-desc">
              {{
                serverOnline
                  ? healthInfo?.label || 'Layanan analisis foto dan penyimpanan lokal siap digunakan.'
                  : 'Layanan lokal belum merespons. Pastikan server aplikasi aktif.'
              }}
            </p>
            <button
              type="button"
              class="server-refresh-btn"
              :disabled="isChecking"
              @click="ensureServerHealth(true)"
            >
              {{ isChecking ? 'Memeriksa ulang...' : 'Periksa ulang layanan' }}
            </button>
          </div>
        </div>
      </div>
    </div>

    <div v-if="showContextStrip" class="nav-context-strip">
      <div class="nav-context-in">
        <ol class="nav-stepper" aria-label="Tahapan pemeriksaan">
          <template v-for="(item, idx) in stepperItems" :key="item.step">
            <li
              class="nav-step"
              :class="{
                'is-active': currentStep === item.step,
                'is-done': currentStep > item.step,
              }"
              :aria-current="currentStep === item.step ? 'step' : undefined"
            >
              <span class="nav-step-num" aria-hidden="true">
                {{ currentStep > item.step ? '✓' : item.step }}
              </span>
              <span>{{ item.label }}</span>
            </li>
            <li v-if="idx < stepperItems.length - 1" class="nav-step-sep" aria-hidden="true">›</li>
          </template>
        </ol>

        <div v-if="clinicalContext" class="nav-patient-cluster">
          <span class="nav-patient-chip">
            <span class="nav-patient-rm">{{ clinicalContext.patientId }}</span>
            <span v-if="clinicalContext.patientName" class="nav-patient-name">
              · {{ clinicalContext.patientName }}
            </span>
            <span v-if="clinicalContext.visitIndex" class="nav-patient-visit">
              Kunjungan ke-{{ clinicalContext.visitIndex }}
            </span>
          </span>

          <RouterLink
            v-if="routeName !== 'riwayat-pasien'"
            class="nav-quick-link is-outline"
            :to="{ name: 'riwayat-pasien', params: { patientId: clinicalContext.patientId } }"
          >
            Riwayat
          </RouterLink>
          <RouterLink
            v-else
            class="nav-quick-link"
            :to="{ name: 'unggah-foto', params: { patientId: clinicalContext.patientId } }"
          >
            + Foto Baru
          </RouterLink>
        </div>
      </div>
    </div>
  </header>

  <!-- Mobile Thumb-Zone Bottom Dock -->
  <nav class="mobile-dock" aria-label="Navigasi cepat ponsel">
    <RouterLink class="mobile-dock-item" to="/" :aria-current="isBeranda ? 'page' : undefined">
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M3 10.5 12 3l9 7.5" />
        <path d="M5 9.5V20a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V9.5" />
      </svg>
      <span>Beranda</span>
    </RouterLink>
    <RouterLink
      class="mobile-dock-item"
      to="/pemeriksaan"
      :aria-current="isExamSection ? 'page' : undefined"
    >
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <circle cx="9" cy="8" r="3.5" />
        <path d="M3 20c0-3.2 2.7-5.5 6-5.5s6 2.3 6 5.5" />
        <path d="M16.5 8.5a2.5 2.5 0 1 1 0 5M19 20c0-2.2-1.1-4-2.8-4.9" />
      </svg>
      <span>Pasien</span>
    </RouterLink>
    <RouterLink
      v-if="clinicalContext && routeName === 'riwayat-pasien'"
      class="mobile-dock-item is-accent"
      :to="{ name: 'unggah-foto', params: { patientId: clinicalContext.patientId } }"
    >
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M4 8a2 2 0 0 1 2-2h2l1.4-2h5.2L16 6h2a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V8Z" />
        <circle cx="12" cy="13" r="3.5" />
      </svg>
      <span>+ Foto</span>
    </RouterLink>
    <button
      v-else
      type="button"
      class="mobile-dock-item is-accent"
      @click="openQuickSearch"
    >
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <circle cx="11" cy="11" r="6.5" />
        <path d="m20 20-4.2-4.2" />
      </svg>
      <span>Cari</span>
    </button>
  </nav>

  <!-- Quick Patient Switcher Modal (Ctrl+K) -->
  <div
    v-if="quickSearchOpen"
    class="qsearch-backdrop"
    role="presentation"
    @click.self="closeQuickSearch"
  >
    <div
      class="qsearch-dialog"
      role="dialog"
      aria-modal="true"
      aria-labelledby="qsearch-title"
    >
      <div class="qsearch-head">
        <svg width="16" height="16" viewBox="0 0 16 16" fill="none" aria-hidden="true">
          <circle cx="7" cy="7" r="4.8" stroke="#2e5e54" stroke-width="1.6" />
          <path d="M10.8 10.8L14 14" stroke="#2e5e54" stroke-width="1.6" stroke-linecap="round" />
        </svg>
        <input
          id="qsearch-title"
          ref="quickSearchInputRef"
          v-model="quickSearchQuery"
          type="search"
          class="qsearch-input"
          placeholder="Cari nomor RM atau nama..."
          aria-label="Cari pasien berdasarkan RM, nama, atau lokasi"
          @keydown="handleQuickInputKeydown"
        />
        <button type="button" class="qsearch-close" aria-label="Tutup pencarian cepat" @click="closeQuickSearch">
          <span class="qsearch-close-desktop">Esc</span>
          <span class="qsearch-close-mobile">Tutup</span>
        </button>
      </div>

      <div class="qsearch-body">
        <p v-if="quickLoading" class="qsearch-state">Memuat daftar pasien...</p>
        <p v-else-if="quickError" class="qsearch-state">{{ quickError }}</p>
        <p v-else-if="filteredQuickPatients.length === 0" class="qsearch-state">
          Tidak ada pasien yang cocok dengan pencarian Anda.
        </p>
        <ul v-else class="qsearch-list">
          <li
            v-for="(item, idx) in filteredQuickPatients"
            :key="item.id"
            class="qsearch-item"
            :class="{ 'is-selected': idx === selectedIndex }"
          >
            <button
              type="button"
              class="qsearch-main"
              @click="navigateToPatient(item.id, 'riwayat')"
            >
              <span class="qsearch-title">
                {{ item.id }}{{ item.nama ? ` · ${item.nama}` : '' }}
              </span>
              <span class="qsearch-sub">
                {{ item.lokasi || 'Lokasi belum dicatat' }} · {{ item.n }} kunjungan
              </span>
            </button>
            <div class="qsearch-actions">
              <button
                type="button"
                class="qsearch-action-btn"
                @click="navigateToPatient(item.id, 'riwayat')"
              >
                Riwayat
              </button>
              <button
                type="button"
                class="qsearch-action-btn is-primary"
                @click="navigateToPatient(item.id, 'unggah')"
              >
                + Foto
              </button>
            </div>
          </li>
        </ul>
      </div>
    </div>
  </div>
</template>
