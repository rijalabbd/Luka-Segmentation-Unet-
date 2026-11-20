<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import {
  ApiError,
  checkServerHealth,
  deletePatient,
  deleteVisit,
  fetchPatient,
  fetchPatientVisits,
} from '@/api/patients'
import AreaComparisonBars from '@/components/AreaComparisonBars.vue'
import MeasurementDetailsSection from '@/components/MeasurementDetailsSection.vue'
import PatientDangerModals from '@/components/PatientDangerModals.vue'
import TrendBadge from '@/components/TrendBadge.vue'
import TrendChart from '@/components/TrendChart.vue'
import VisitHistoryTable from '@/components/VisitHistoryTable.vue'
import type { PatientSummary, VisitRecord } from '@/types/patient'
import { formatDateID } from '@/utils/formatters'
import { buildH5Verdict, filterH5DisplayWarnings } from '@/utils/h5Summary'
import { sortVisitsChronologically } from '@/utils/trendChart'

const route = useRoute()
const router = useRouter()
const patientId = computed(() => String(route.params.patientId ?? '').trim())

const serverOnline = ref<boolean | null>(null)
const healthLabel = ref('Memeriksa server...')

type LoadErrorKind = '' | 'offline' | 'not_found' | 'invalid_id' | 'other'

const patient = ref<PatientSummary | null>(null)
const finalVisits = ref<VisitRecord[]>([])
const isLoading = ref(true)
const loadErrorKind = ref<LoadErrorKind>('')

const visitToDelete = ref<VisitRecord | null>(null)
const showDeletePatientModal = ref(false)
const isDeletingVisit = ref(false)
const isDeletingPatient = ref(false)
const deleteVisitError = ref('')
const deletePatientError = ref('')
const deletePatientBtnRef = ref<HTMLButtonElement | null>(null)
let lastModalOpener: HTMLElement | null = null

const toastMessage = ref('')
let toastTimer: ReturnType<typeof setTimeout> | undefined

const sortedVisits = computed(() => sortVisitsChronologically(finalVisits.value))
const latestVisit = computed<VisitRecord | null>(() =>
  sortedVisits.value.length > 0 ? sortedVisits.value[sortedVisits.value.length - 1] ?? null : null,
)
const previousBeforeLatest = computed<VisitRecord | null>(() =>
  sortedVisits.value.length >= 2 ? sortedVisits.value[sortedVisits.value.length - 2] ?? null : null,
)

const patientProfileLine = computed(() => {
  const p = patient.value
  if (!p) return ''
  const parts: string[] = []
  if (p.umur !== null && p.umur !== undefined) parts.push(`${p.umur} tahun`)
  if (p.jk) parts.push(p.jk)
  if (p.lokasi) parts.push(p.lokasi)
  return parts.join(' · ')
})

const verdict = computed(() => buildH5Verdict(sortedVisits.value, patient.value))

const latestWarnings = computed(() => {
  const v = latestVisit.value
  if (!v) return []
  return filterH5DisplayWarnings(v.warnings, v.pac_basis, v.pac)
})

function showToast(msg: string) {
  toastMessage.value = msg
  if (toastTimer) clearTimeout(toastTimer)
  toastTimer = setTimeout(() => { toastMessage.value = '' }, 5000)
}

function openDeleteVisitModal(visit: VisitRecord) {
  lastModalOpener = document.activeElement as HTMLElement | null
  deleteVisitError.value = ''
  visitToDelete.value = visit
}

function openDeletePatientModal() {
  lastModalOpener = deletePatientBtnRef.value
  deletePatientError.value = ''
  showDeletePatientModal.value = true
}

function closeModals() {
  if (isDeletingVisit.value || isDeletingPatient.value) return
  visitToDelete.value = null
  showDeletePatientModal.value = false
  nextTick(() => {
    if (lastModalOpener && document.contains(lastModalOpener)) {
      lastModalOpener.focus()
    }
  })
}

async function handleConfirmDeleteVisit() {
  const target = visitToDelete.value
  if (!target || isDeletingVisit.value) return
  const deletedNum = target.visit_index ?? sortedVisits.value.length
  const prev = previousBeforeLatest.value
  deleteVisitError.value = ''
  isDeletingVisit.value = true
  try {
    await deleteVisit(target.id)
    visitToDelete.value = null
    await loadPageData()
    const msg = prev
      ? `Kunjungan ke-${deletedNum} dihapus. Kunjungan ke-${prev.visit_index ?? deletedNum - 1} kini menjadi kunjungan terakhir.`
      : 'Kunjungan pertama dihapus. Pasien ini belum punya kunjungan.'
    showToast(msg)
  } catch (err) {
    deleteVisitError.value =
      err instanceof ApiError && err.status !== 0
        ? 'Gagal menghapus kunjungan terakhir.'
        : 'Tidak bisa terhubung ke server.'
  } finally {
    isDeletingVisit.value = false
  }
}

async function handleConfirmDeletePatient() {
  if (!patient.value || isDeletingPatient.value) return
  deletePatientError.value = ''
  isDeletingPatient.value = true
  try {
    await deletePatient(patient.value.id)
    showDeletePatientModal.value = false
    await router.push('/pemeriksaan')
  } catch (err) {
    deletePatientError.value =
      err instanceof ApiError && err.status !== 0
        ? 'Gagal menghapus data pasien.'
        : 'Tidak bisa terhubung ke server.'
  } finally {
    isDeletingPatient.value = false
  }
}

async function loadPageData() {
  if (!patientId.value) {
    loadErrorKind.value = 'invalid_id'
    isLoading.value = false
    return
  }

  isLoading.value = true
  loadErrorKind.value = ''

  checkServerHealth()
    .then((h) => {
      serverOnline.value = h.status === 'ok'
      healthLabel.value = h.status === 'ok' ? 'Server terhubung' : 'Server tidak terhubung'
    })
    .catch(() => {
      serverOnline.value = false
      healthLabel.value = 'Server tidak terhubung'
    })

  try {
    const [p, visits] = await Promise.all([
      fetchPatient(patientId.value),
      fetchPatientVisits(patientId.value, 'final'),
    ])
    patient.value = p
    finalVisits.value = visits
    document.title = `Riwayat ${p.id} · WoundAI`
  } catch (err) {
    if (err instanceof ApiError && err.status === 404) {
      loadErrorKind.value = 'not_found'
    } else if (
      err instanceof ApiError &&
      (err.status === 0 || err.status === 502 || err.status === 503 || err.status === 504)
    ) {
      loadErrorKind.value = 'offline'
    } else {
      loadErrorKind.value = 'other'
    }
  } finally {
    isLoading.value = false
  }
}

onMounted(() => loadPageData())
onBeforeUnmount(() => { if (toastTimer) clearTimeout(toastTimer) })
watch(() => route.params.patientId, () => loadPageData())
</script>

<template>
  <div class="h5-page">
    <a class="skip-link" href="#main-content">Lewati ke konten utama</a>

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
            <RouterLink to="/">Beranda</RouterLink>
            <RouterLink to="/pemeriksaan" aria-current="page">Pemeriksaan</RouterLink>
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

    <main id="main-content" class="main-container">
      <nav class="back-nav" aria-label="Kembali">
        <RouterLink class="back-link" to="/pemeriksaan">← Daftar pasien</RouterLink>
      </nav>

      <h1 class="page-title">Riwayat Pasien</h1>

      <div v-if="loadErrorKind" id="load-error-banner" class="error-banner" role="alert">
        <template v-if="loadErrorKind === 'not_found'">
          <div>
            <strong>Pasien tidak ditemukan.</strong>
          </div>
          <RouterLink class="btn btn-primary" to="/pemeriksaan">Kembali ke daftar pasien</RouterLink>
        </template>
        <template v-else-if="loadErrorKind === 'invalid_id'">
          <div>
            <strong>Kode pasien tidak valid.</strong>
          </div>
          <RouterLink class="btn btn-primary" to="/pemeriksaan">Kembali ke daftar pasien</RouterLink>
        </template>
        <template v-else-if="loadErrorKind === 'offline'">
          <div>
            <strong>Riwayat belum bisa dimuat</strong>
            <p>Tidak bisa terhubung ke server.</p>
          </div>
          <button class="btn btn-primary" type="button" @click="loadPageData">Coba lagi</button>
        </template>
        <template v-else>
          <div>
            <strong>Riwayat belum bisa dimuat</strong>
            <p>Terjadi kesalahan saat memuat riwayat. Coba lagi.</p>
          </div>
          <button class="btn btn-primary" type="button" @click="loadPageData">Coba lagi</button>
        </template>
      </div>

      <div v-else-if="isLoading" id="loadingSkeleton" class="h5-skeleton" role="status">
        <span class="sr">Memuat riwayat...</span>
        <div class="card skel-summary" aria-hidden="true">
          <div class="skel-line skel-title"></div>
          <div class="skel-line skel-sub"></div>
          <div class="skel-line skel-badge"></div>
          <div class="skel-line skel-verdict"></div>
          <div class="skel-line skel-bar"></div>
          <div class="skel-line skel-bar"></div>
          <div class="skel-line skel-btn"></div>
        </div>
        <div class="card skel-list" aria-hidden="true">
          <div class="skel-line skel-list-head"></div>
          <div class="skel-line skel-row"></div>
          <div class="skel-line skel-row"></div>
        </div>
      </div>

      <div v-else-if="patient" class="h5-workspace">
        <section id="overview" class="card summary-card" aria-labelledby="ov-name" style="--stagger: 0">
          <div class="name-row">
            <h2 id="ov-name" class="name">{{ patient.nama || 'Pasien Tanpa Inisial' }}</h2>
            <span class="rm">{{ patient.id }}</span>
          </div>

          <p v-if="patientProfileLine" class="profile-line">{{ patientProfileLine }}</p>

          <div class="verdict-block">
            <TrendBadge
              v-if="verdict.showBadge && verdict.badge"
              :tone="verdict.badge.tone"
              :label="verdict.badge.label"
            />
            <p class="verdict-text">{{ verdict.sentence }}</p>
          </div>

          <div v-if="verdict.showBars && verdict.barsParams" class="summary-bars-wrap">
            <AreaComparisonBars
              :awal="verdict.barsParams.awal"
              :sekarang="verdict.barsParams.sekarang"
              :unit="verdict.barsParams.unit"
              :trend-class="verdict.trendClass"
            />
          </div>

          <div v-if="latestWarnings.length > 0" class="warnings-list">
            <p v-for="w in latestWarnings" :key="w.code" class="warning-line">
              <svg class="i-warn" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                <path d="M12 3 2.5 20h19L12 3Z" />
                <path d="M12 10v4M12 17h.01" />
              </svg>
              <span>{{ w.text }}</span>
            </p>
          </div>

          <p v-if="sortedVisits.length > 0 && latestVisit" class="summary-meta">
            {{ sortedVisits.length }} kunjungan · terakhir {{ formatDateID(latestVisit.visit_date) }}
          </p>

          <div class="summary-cta">
            <RouterLink
              id="btnNewVisit"
              class="btn btn-primary"
              :to="`/pemeriksaan/${encodeURIComponent(patientId)}/unggah`"
            >
              Tambah Kunjungan
            </RouterLink>
          </div>
        </section>

        <TrendChart :visits="sortedVisits" :patient-id="patient.id" style="--stagger: 1" />

        <VisitHistoryTable
          :visits="sortedVisits"
          :allow-delete="true"
          style="--stagger: 2"
          @request-delete="openDeleteVisitModal"
        />

        <MeasurementDetailsSection v-if="sortedVisits.length > 0" :visits="sortedVisits" style="--stagger: 3" />

        <section id="dangerZone" class="danger" aria-labelledby="t-danger" style="--stagger: 4">
          <div>
            <h2 id="t-danger">Zona Bahaya</h2>
            <p>Menghapus pasien ini beserta semua kunjungan dan fotonya. Tidak bisa dibatalkan.</p>
          </div>
          <button
            id="bDelPatient"
            ref="deletePatientBtnRef"
            class="btn btn-danger-o"
            type="button"
            @click="openDeletePatientModal"
          >
            Hapus Seluruh Data Pasien
          </button>
        </section>
      </div>
    </main>

    <PatientDangerModals
      v-if="patient"
      :patient="patient"
      :visit-to-delete="visitToDelete"
      :previous-visit="previousBeforeLatest"
      :visit-count="sortedVisits.length"
      :show-patient-modal="showDeletePatientModal"
      :is-deleting-visit="isDeletingVisit"
      :is-deleting-patient="isDeletingPatient"
      :visit-error="deleteVisitError"
      :patient-error="deletePatientError"
      @close="closeModals"
      @confirm-delete-visit="handleConfirmDeleteVisit"
      @confirm-delete-patient="handleConfirmDeletePatient"
    />

    <div aria-live="polite">
      <Transition name="h5-toast">
        <div v-if="toastMessage" class="toast" role="status">{{ toastMessage }}</div>
      </Transition>
    </div>
  </div>
</template>

<style scoped src="../assets/h5_riwayat.css"></style>
