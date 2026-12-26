<script setup lang="ts">
import '@fontsource/poppins/400.css'
import '@fontsource/poppins/500.css'
import '@fontsource/poppins/600.css'
import '@fontsource/poppins/700.css'
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import {
  ApiError,
  confirmVisit,
  deleteVisit,
  fetchPatient,
  fetchPatientVisits,
  fetchVisit,
  resolveStorageUrl,
} from '@/api/patients'
import { setClinicalContext } from '@/composables/useClinicalContext'
import type { PatientSummary, VisitRecord } from '@/types/patient'
import PacFinalCard from '@/components/PacFinalCard.vue'
import PacPreviewCard from '@/components/PacPreviewCard.vue'
import NarrativeTabs from '@/components/NarrativeTabs.vue'
import RulerCalibration from '@/components/RulerCalibration.vue'
import VisitActionModals from '@/components/VisitActionModals.vue'
import WarmAmbientBg from '@/components/WarmAmbientBg.vue'
import { copyTextToClipboard } from '@/utils/clipboard'
import { formatDateID, formatDecimalID } from '@/utils/formatters'

const BASELINE_WOUND_CARE_TEXT =
  'Jaga balutan luka tetap bersih dan kering, kurangi tumpuan atau tekanan berlebih pada area ulkus, serta patuhi jadwal kontrol rutin bersama perawat atau dokter.'

const route = useRoute()
const router = useRouter()

const visitId = computed(() => Number(route.params.visitId))

const visit = ref<VisitRecord | null>(null)
const patient = ref<PatientSummary | null>(null)
const finalVisits = ref<VisitRecord[]>([])
const isLoading = ref(true)
const loadError = ref('')
const showMaskOverlay = ref(true)

const isDraft = computed(() => visit.value?.status === 'draft')
const isCalibrated = computed(
  () => visit.value?.measure_mode === 'calibrated' && visit.value?.area_cm2 !== null,
)

const isBaselineVisit = computed(() => {
  if (!visit.value) return false
  if (visit.value.status === 'draft') {
    return visit.value.preview ? visit.value.preview.is_baseline : finalVisits.value.length === 0
  }
  return visit.value.visit_index === 1
})

const isZeroArea = computed(() =>
  Boolean(visit.value && (visit.value.n_wound_px <= 0 || visit.value.area_pct <= 0)),
)
const isZeroBaseline = computed(
  () => isDraft.value && isBaselineVisit.value && isZeroArea.value,
)
const isZeroFollowUp = computed(
  () => isDraft.value && !isBaselineVisit.value && isZeroArea.value,
)

const displayVisitNumber = computed(() => {
  if (!visit.value) return 1
  if (visit.value.visit_index !== null) return visit.value.visit_index
  return finalVisits.value.length + 1
})

const statusChipLabel = computed(() => {
  if (!visit.value) return ''
  return visit.value.status === 'draft' ? 'Belum disimpan' : 'Tersimpan'
})

const statusChipClass = computed(() => {
  if (!visit.value || visit.value.status === 'draft') return 'draft'
  return isBaselineVisit.value ? 'base' : 'final'
})

const guidanceBanner = computed(() => {
  if (!visit.value) return null
  if (isZeroBaseline.value) {
    return {
      cls: 'draft',
      text: 'Area luka tidak terdeteksi (0,0%) pada pemeriksaan pertama. Silakan pilih Foto Ulang agar acuan awal valid.',
    }
  }
  if (isDraft.value) {
    return {
      cls: 'draft',
      text: 'Periksa garis hijau batas luka pada foto, lalu pilih Setujui dan Simpan.',
    }
  }
  if (isBaselineVisit.value) {
    return {
      cls: 'base',
      text: 'Ini pemeriksaan awal. Perubahan luas tersedia mulai pemeriksaan kedua.',
    }
  }
  return null
})

const patientAttrs = computed(() => {
  const p = patient.value
  if (!p) return []
  const items: string[] = []
  if (p.umur !== null && p.umur !== undefined) items.push(`${p.umur} tahun`)
  if (p.jk) items.push(p.jk)
  return items
})

const baselineFinalVisit = computed<VisitRecord | null>(
  () => finalVisits.value.find((v) => v.visit_index === 1) ?? finalVisits.value[0] ?? null,
)

const originalImageUrl = computed(() => resolveStorageUrl(visit.value?.image_path))
const segmentationDisplayUrl = computed(() => {
  if (!visit.value) return ''
  if (!showMaskOverlay.value) return resolveStorageUrl(visit.value.image_path)
  return resolveStorageUrl(visit.value.overlay_path || visit.value.image_path)
})

const baselinePhotoDisplayUrl = computed(() => {
  const base = baselineFinalVisit.value
  if (!base) return ''
  if (!showMaskOverlay.value) return resolveStorageUrl(base.image_path)
  return resolveStorageUrl(base.overlay_path || base.image_path)
})

const hasAnyPhoto = computed(() =>
  Boolean(
    isBaselineVisit.value
      ? originalImageUrl.value || segmentationDisplayUrl.value
      : baselinePhotoDisplayUrl.value || segmentationDisplayUrl.value,
  ),
)

const woundPixelsText = computed(() => {
  const n = visit.value?.n_wound_px ?? 0
  return Math.round(n).toLocaleString('id-ID')
})

const toastMessage = ref('')
let toastTimer: ReturnType<typeof setTimeout> | undefined
const baselineGuideCopied = ref(false)
let baselineGuideTimer: ReturnType<typeof setTimeout> | undefined
const zoomedPhoto = ref<{ src: string; title: string } | null>(null)

function openZoom(src: string | null | undefined, title: string) {
  if (!src) return
  zoomedPhoto.value = { src, title }
}

function closeZoom() {
  zoomedPhoto.value = null
}

function handleZoomKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape' && zoomedPhoto.value) {
    closeZoom()
  }
}

const showSaveModal = ref(false)
const showDiscardModal = ref(false)
const saveModalError = ref('')
const discardModalError = ref('')
const isConfirming = ref(false)
const isDiscarding = ref(false)
const hasUnsavedCalibration = ref(false)

const saveOpenerRef = ref<HTMLButtonElement | null>(null)
const discardOpenerRef = ref<HTMLButtonElement | null>(null)
let lastModalOpener: HTMLButtonElement | null = null

const saveModalDescription = computed(() => {
  if (!visit.value) return ''
  if (isBaselineVisit.value) {
    return `Pemeriksaan pertama (${formatDateID(visit.value.visit_date)}) akan disimpan sebagai acuan awal pasien ${visit.value.patient_id}.`
  }
  return `Hasil kunjungan ke-${displayVisitNumber.value} (${formatDateID(visit.value.visit_date)}) dan perhitungan perubahan luas akan disimpan ke riwayat pasien ${visit.value.patient_id}.`
})

function showToast(msg: string) {
  toastMessage.value = msg
  if (toastTimer) clearTimeout(toastTimer)
  const wordCount = msg.trim().split(/\s+/).filter(Boolean).length
  const durationMs = Math.max(4500, wordCount * 400 + 2000)
  toastTimer = setTimeout(() => { toastMessage.value = '' }, durationMs)
}

async function handleCopyBaselineGuide() {
  const copied = await copyTextToClipboard(BASELINE_WOUND_CARE_TEXT)
  if (copied) {
    baselineGuideCopied.value = true
    if (baselineGuideTimer) clearTimeout(baselineGuideTimer)
    baselineGuideTimer = setTimeout(() => {
      baselineGuideCopied.value = false
    }, 2000)
  }
  showToast(
    copied
      ? 'Panduan perawatan luka disalin ke papan klip.'
      : 'Gagal menyalin otomatis. Silakan sorot teks lalu salin manual.',
  )
}

function handleVisitUpdated(updated: VisitRecord) {
  visit.value = updated
}

function handleCalibrationConflict(msg: string) {
  showToast(msg)
  loadPageData()
}

function openSaveModal() {
  if (!isDraft.value) return
  lastModalOpener = saveOpenerRef.value
  saveModalError.value = ''
  showSaveModal.value = true
}

function openDiscardModal() {
  if (!isDraft.value) return
  lastModalOpener = discardOpenerRef.value
  discardModalError.value = ''
  showDiscardModal.value = true
}

function closeModals() {
  if (isConfirming.value || isDiscarding.value) return
  showSaveModal.value = false
  showDiscardModal.value = false
  nextTick(() => lastModalOpener?.focus())
}

async function handleConfirmAndSave() {
  if (!visit.value || isConfirming.value) return

  saveModalError.value = ''
  isConfirming.value = true
  try {
    const confirmZero = isZeroFollowUp.value
    const confirmed = await confirmVisit(visit.value.id, confirmZero)
    visit.value = confirmed
    showSaveModal.value = false
    showToast('Hasil pemeriksaan berhasil disimpan.')
    try {
      finalVisits.value = await fetchPatientVisits(confirmed.patient_id, 'final')
    } catch {
      // Abaikan jika pemuatan ulang daftar final gagal; kunjungan utama sudah tersimpan
    }
    setClinicalContext({
      patientId: confirmed.patient_id,
      patientName: patient.value?.nama ?? null,
      visitIndex: confirmed.visit_index ?? displayVisitNumber.value,
      visitStatus: confirmed.status,
      location: patient.value?.lokasi ?? null,
    })
  } catch (err) {
    saveModalError.value =
      err instanceof ApiError ? err.message : 'Terjadi kesalahan saat menyimpan kunjungan.'
  } finally {
    isConfirming.value = false
  }
}

async function handleDiscardAndRetake() {
  if (!visit.value || isDiscarding.value) return
  discardModalError.value = ''
  isDiscarding.value = true
  const targetPatientId = visit.value.patient_id
  try {
    await deleteVisit(visit.value.id)
    showDiscardModal.value = false
    await router.push(`/pemeriksaan/${encodeURIComponent(targetPatientId)}/unggah`)
  } catch (err) {
    discardModalError.value =
      err instanceof ApiError ? err.message : 'Gagal menghapus pemeriksaan yang belum disimpan.'
    isDiscarding.value = false
  }
}

async function loadPageData() {
  document.title = 'Hasil Pemeriksaan Luka · WoundAI'
  hasUnsavedCalibration.value = false
  if (!Number.isInteger(visitId.value) || visitId.value <= 0) {
    loadError.value = 'ID kunjungan tidak valid.'
    isLoading.value = false
    return
  }

  isLoading.value = true
  loadError.value = ''

  try {
    const v = await fetchVisit(visitId.value)
    visit.value = v
    document.title = `Hasil Kunjungan ${v.patient_id} · WoundAI`
    const [p, finals] = await Promise.all([
      fetchPatient(v.patient_id),
      fetchPatientVisits(v.patient_id, 'final'),
    ])
    patient.value = p
    finalVisits.value = finals
    setClinicalContext({
      patientId: v.patient_id,
      patientName: p?.nama ?? null,
      visitIndex: displayVisitNumber.value,
      visitStatus: v.status,
      location: p?.lokasi ?? null,
    })
  } catch (err) {
    loadError.value = err instanceof ApiError ? err.message : 'Gagal memuat detail kunjungan.'
  } finally {
    isLoading.value = false
  }
}

onMounted(() => {
  loadPageData()
  if (typeof window !== 'undefined') {
    window.addEventListener('keydown', handleZoomKeydown)
  }
})
onBeforeUnmount(() => {
  if (toastTimer) clearTimeout(toastTimer)
  if (baselineGuideTimer) clearTimeout(baselineGuideTimer)
  if (typeof window !== 'undefined') {
    window.removeEventListener('keydown', handleZoomKeydown)
  }
})
watch(() => route.params.visitId, () => loadPageData())
</script>

<template>
  <div class="h4-page">
    <WarmAmbientBg variant="workspace" />
    <a class="skip-link" href="#main-content">Lewati ke konten utama</a>

    <main id="main-content" class="main-container">
      <nav class="crumb" aria-label="Breadcrumb">
        <RouterLink
          v-if="visit && !isDraft"
          id="crumbBackLink"
          :to="`/pasien/${encodeURIComponent(visit.patient_id)}`"
        >
          <span aria-hidden="true">←</span>
          Kembali ke Riwayat {{ visit.patient_id }}
        </RouterLink>
        <template v-else-if="visit">
          <RouterLink
            id="crumbBackLink"
            :to="`/pemeriksaan/${encodeURIComponent(visit.patient_id)}/unggah`"
          >
            <span aria-hidden="true">←</span>
            Kembali ke Unggah Foto
          </RouterLink>
          <span class="crumb-sep" aria-hidden="true">/</span>
          <span aria-current="page">{{ visit.patient_id }}</span>
        </template>
        <RouterLink v-else id="crumbBackLink" to="/pemeriksaan">
          <span aria-hidden="true">←</span>
          Kembali ke Pilih Pasien
        </RouterLink>
      </nav>

      <div class="title-row">
        <div>
          <span class="k-accent-bar" aria-hidden="true"></span>
          <h1>Hasil Pemeriksaan Luka</h1>
          <div v-if="visit" class="visit-meta">
            <span id="visitMeta">
              Kunjungan ke-{{ displayVisitNumber }} · {{ formatDateID(visit.visit_date) }}
            </span>
            <span id="chip" class="chip" :class="statusChipClass">{{ statusChipLabel }}</span>
          </div>
        </div>
      </div>

      <div v-if="loadError" id="load-error-banner" class="error-banner" role="alert">
        <div>
          <strong>Gagal memuat data kunjungan</strong>
          <p>{{ loadError }}</p>
        </div>
        <button id="btn-retry-load" class="btn btn-primary" type="button" @click="loadPageData">
          Coba lagi
        </button>
      </div>

      <div v-else-if="isLoading" class="panel metric" role="status">
        Memuat detail hasil pemeriksaan...
      </div>

      <div v-else-if="visit" class="h4-workspace">
        <section class="patient" aria-label="Informasi pasien">
          <span class="p-accent-bar" aria-hidden="true"></span>
          <div class="p-line">
            <span class="rm">{{ visit.patient_id }}</span>
            <span v-if="patient?.nama" class="p-name">{{ patient.nama }}</span>
            <span v-if="patientAttrs.length" class="p-row-attrs">
              <span v-for="(attr, idx) in patientAttrs" :key="idx">{{ attr }}</span>
            </span>
            <span v-if="patient?.lokasi" class="p-loc">
              Lokasi ulkus: <b>{{ patient.lokasi }}</b>
            </span>
          </div>
        </section>

        <div v-if="guidanceBanner" id="bannerBox">
          <div class="banner" :class="guidanceBanner.cls" role="status">
            <span>{{ guidanceBanner.text }}</span>
          </div>
        </div>

        <div class="layout">
          <div>
            <section class="panel viz" aria-labelledby="t-viz">
              <div class="viz-head">
                <div class="viz-title-row">
                  <h2 id="t-viz">Foto dan Batas Luka</h2>
                  <details class="info-pop">
                    <summary aria-label="Info piksel foto">?</summary>
                    <div class="info-pop-body" role="note">
                      Terdeteksi {{ woundPixelsText }} piksel luka dari 65.536 piksel foto
                      (256×256).
                    </div>
                  </details>
                </div>
                <div v-if="hasAnyPhoto" class="viz-controls">
                  <div class="legend">
                    <span class="sw" aria-hidden="true"></span>
                    <span>Batas luka (garis hijau)</span>
                  </div>
                  <label class="overlay-toggle" for="toggle-mask-overlay">
                    <input id="toggle-mask-overlay" v-model="showMaskOverlay" type="checkbox" />
                    <span>Tampilkan garis luka</span>
                  </label>
                </div>
              </div>

              <div v-if="!isBaselineVisit" class="pair">
                <figure id="figAwal" class="fig">
                  <div class="fig-label">Pemeriksaan pertama (Awal)</div>
                  <div class="fig-frame" :class="{ 'is-zoomable': Boolean(baselinePhotoDisplayUrl) }">
                    <img
                      v-if="baselinePhotoDisplayUrl"
                      id="imgBaseline"
                      :src="baselinePhotoDisplayUrl"
                      decoding="async"
                      role="button"
                      tabindex="0"
                      title="Ketuk untuk memperbesar"
                      :alt="
                        showMaskOverlay
                          ? 'Foto luka pada pemeriksaan pertama sebagai pembanding awal'
                          : 'Foto asli luka pada pemeriksaan pertama sebagai pembanding awal'
                      "
                      @click="openZoom(baselinePhotoDisplayUrl, 'Pemeriksaan pertama (Awal)')"
                      @keydown.enter.prevent="openZoom(baselinePhotoDisplayUrl, 'Pemeriksaan pertama (Awal)')"
                      @keydown.space.prevent="openZoom(baselinePhotoDisplayUrl, 'Pemeriksaan pertama (Awal)')"
                    />
                    <span v-else class="m-sub">Foto awal tidak tersedia</span>
                  </div>
                </figure>
                <figure id="figSekarang" class="fig">
                  <div class="fig-label">Pemeriksaan sekarang</div>
                  <div class="fig-frame" :class="{ 'is-zoomable': Boolean(segmentationDisplayUrl) }">
                    <Transition name="h4-img-fade" mode="out-in">
                      <img
                        v-if="segmentationDisplayUrl"
                        id="imgSegmentation"
                        :key="segmentationDisplayUrl"
                        :src="segmentationDisplayUrl"
                        decoding="async"
                        role="button"
                        tabindex="0"
                        title="Ketuk untuk memperbesar"
                        :alt="
                          showMaskOverlay
                            ? 'Foto luka pemeriksaan sekarang dengan garis hijau batas luka'
                            : 'Foto asli luka pemeriksaan sekarang'
                        "
                        @click="openZoom(segmentationDisplayUrl, 'Pemeriksaan sekarang')"
                        @keydown.enter.prevent="openZoom(segmentationDisplayUrl, 'Pemeriksaan sekarang')"
                        @keydown.space.prevent="openZoom(segmentationDisplayUrl, 'Pemeriksaan sekarang')"
                      />
                      <span v-else key="no-seg-follow" class="m-sub">Foto pemeriksaan tidak tersedia</span>
                    </Transition>
                  </div>
                </figure>
              </div>

              <div v-else class="pair">
                <figure class="fig">
                  <div class="fig-label">Foto Asli</div>
                  <div class="fig-frame" :class="{ 'is-zoomable': Boolean(originalImageUrl) }">
                    <img
                      v-if="originalImageUrl"
                      id="imgOriginal"
                      :src="originalImageUrl"
                      decoding="async"
                      role="button"
                      tabindex="0"
                      title="Ketuk untuk memperbesar"
                      alt="Foto asli luka pada pemeriksaan pertama"
                      @click="openZoom(originalImageUrl, 'Foto Asli')"
                      @keydown.enter.prevent="openZoom(originalImageUrl, 'Foto Asli')"
                      @keydown.space.prevent="openZoom(originalImageUrl, 'Foto Asli')"
                    />
                    <span v-else class="m-sub">Foto asli tidak tersedia</span>
                  </div>
                </figure>
                <figure class="fig">
                  <div class="fig-label">Batas Luka</div>
                  <div class="fig-frame" :class="{ 'is-zoomable': Boolean(segmentationDisplayUrl) }">
                    <Transition name="h4-img-fade" mode="out-in">
                      <img
                        v-if="segmentationDisplayUrl"
                        id="imgSegmentation"
                        :key="segmentationDisplayUrl"
                        :src="segmentationDisplayUrl"
                        decoding="async"
                        role="button"
                        tabindex="0"
                        title="Ketuk untuk memperbesar"
                        :alt="
                          showMaskOverlay
                            ? 'Foto luka dengan garis hijau batas luka'
                            : 'Foto asli luka pada pemeriksaan pertama'
                        "
                        @click="openZoom(segmentationDisplayUrl, 'Batas Luka')"
                        @keydown.enter.prevent="openZoom(segmentationDisplayUrl, 'Batas Luka')"
                        @keydown.space.prevent="openZoom(segmentationDisplayUrl, 'Batas Luka')"
                      />
                      <span v-else key="no-seg-base" class="m-sub">Foto batas luka tidak tersedia</span>
                    </Transition>
                  </div>
                </figure>
              </div>
            </section>

            <RulerCalibration
              v-if="isDraft"
              :visit="visit"
              :image-url="originalImageUrl"
              @updated="handleVisitUpdated"
              @conflict="handleCalibrationConflict"
              @notify="showToast"
              @dirty-change="hasUnsavedCalibration = $event"
            />
          </div>

          <div class="metrics">
            <PacPreviewCard
              v-if="isDraft && visit.preview"
              :preview="visit.preview"
              :baseline-visit="baselineFinalVisit"
              :current-area-pct="visit.area_pct"
              :current-area-cm2="visit.area_cm2"
              :is-zero-follow-up-area="isZeroFollowUp"
            />
            <PacFinalCard
              v-else-if="!isDraft"
              :visit="visit"
              :baseline-visit="baselineFinalVisit"
            />

            <section v-if="isBaselineVisit" class="panel metric" aria-labelledby="m1">
              <div class="m-head">
                <div id="m1" class="m-label">Luas luka</div>
                <span id="modeBadge" class="modebadge" :class="isCalibrated ? 'cal' : 'rel'">
                  {{ isCalibrated ? 'Terkalibrasi cm²' : 'Dari foto' }}
                </span>
              </div>
              <div id="areaVal" class="m-value">
                {{
                  isCalibrated && visit.area_cm2 !== null
                    ? `${formatDecimalID(visit.area_cm2, 1)} cm²`
                    : `${formatDecimalID(visit.area_pct, 1)}%`
                }}
              </div>
              <div id="areaSub" class="m-sub">
                {{
                  isCalibrated
                    ? `setara ${formatDecimalID(visit.area_pct, 1)}% dari luas foto`
                    : 'dari luas foto'
                }}
              </div>
              <div
                v-if="isCalibrated && visit.scale_cm_per_px !== null"
                id="areaScale"
                class="m-sub m-scale"
              >
                Skala {{ formatDecimalID(visit.scale_cm_per_px, 4) }} cm/px<template
                  v-if="visit.calib_length_cm !== null"
                >
                  (penggaris {{ formatDecimalID(visit.calib_length_cm, 1) }} cm)
                </template>
              </div>
            </section>
          </div>
        </div>

        <NarrativeTabs
          v-if="!isDraft"
          :visit="visit"
          :is-baseline="isBaselineVisit"
          @notify="showToast"
        />

        <section
          v-if="!isDraft && isBaselineVisit"
          id="baselineWoundCareGuide"
          class="panel baseline-care-card"
          aria-labelledby="baseline-care-title"
        >
          <div class="baseline-care-head">
            <h2 id="baseline-care-title">Panduan Umum Perawatan Luka</h2>
            <button
              id="btnCopyBaselineGuide"
              class="btn-guide-copy"
              :class="{ 'is-copied': baselineGuideCopied }"
              type="button"
              @click="handleCopyBaselineGuide"
            >
              {{ baselineGuideCopied ? '✓ Tersalin' : 'Salin panduan' }}
            </button>
          </div>
          <p class="baseline-care-body">{{ BASELINE_WOUND_CARE_TEXT }}</p>
        </section>

        <div v-if="isDraft" id="actions" class="actions">
          <div class="btn-row">
            <button
              id="bDiscard"
              ref="discardOpenerRef"
              class="btn btn-secondary"
              type="button"
              @click="openDiscardModal"
            >
              Foto Ulang
            </button>
            <button
              id="bSave"
              ref="saveOpenerRef"
              class="btn btn-primary"
              type="button"
              :disabled="isZeroBaseline"
              @click="openSaveModal"
            >
              Setujui dan Simpan
            </button>
          </div>
        </div>

        <div v-else id="actions" class="actions">
          <div class="btn-row">
            <RouterLink id="btnNextPatient" class="btn btn-secondary" to="/pemeriksaan">
              Pasien berikutnya
            </RouterLink>
            <RouterLink
              id="btnHistory"
              class="btn btn-primary"
              :to="`/pasien/${encodeURIComponent(visit.patient_id)}`"
            >
              Lihat riwayat
            </RouterLink>
          </div>
        </div>

        <div class="disclaimer">
          <p>Hasil ini merupakan estimasi dari foto, bukan diagnosis medis.</p>
        </div>
      </div>
    </main>

    <VisitActionModals
      :show-save="showSaveModal"
      :show-discard="showDiscardModal"
      :save-description="saveModalDescription"
      :visit-number="displayVisitNumber"
      :is-confirming="isConfirming"
      :is-discarding="isDiscarding"
      :save-error="saveModalError"
      :discard-error="discardModalError"
      :require-zero-area-confirm="isZeroFollowUp"
      :has-unsaved-calibration="hasUnsavedCalibration"
      @close="closeModals"
      @confirm-save="handleConfirmAndSave"
      @confirm-discard="handleDiscardAndRetake"
    />

    <Teleport to="body">
      <Transition name="h4-toast">
        <div
          v-if="zoomedPhoto"
          id="h4PhotoZoomModal"
          class="h4-zoom-backdrop"
          role="dialog"
          aria-modal="true"
          :aria-label="zoomedPhoto.title"
          @click.self="closeZoom"
        >
          <div class="h4-zoom-card">
            <div class="h4-zoom-head">
              <h2>{{ zoomedPhoto.title }}</h2>
              <button id="h4ZoomCloseBtn" class="h4-zoom-close" type="button" @click="closeZoom">
                Tutup
              </button>
            </div>
            <img :src="zoomedPhoto.src" :alt="zoomedPhoto.title" class="h4-zoom-img" />
          </div>
        </div>
      </Transition>
    </Teleport>

    <div aria-live="polite">
      <Transition name="h4-toast">
        <div v-if="toastMessage" class="toast" role="status">{{ toastMessage }}</div>
      </Transition>
    </div>
  </div>
</template>

<style scoped src="../assets/h4_hasil.css"></style>
