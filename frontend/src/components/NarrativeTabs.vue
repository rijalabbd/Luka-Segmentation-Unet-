<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref } from 'vue'
import type { VisitRecord } from '@/types/patient'
import { copyTextToClipboard } from '@/utils/clipboard'

interface Props {
  visit: VisitRecord
  isBaseline: boolean
}

const props = defineProps<Props>()

const emit = defineEmits<{
  notify: [message: string]
}>()

const activeTab = ref<'clinician' | 'patient'>('clinician')
const tabClinRef = ref<HTMLButtonElement | null>(null)
const tabPatRef = ref<HTMLButtonElement | null>(null)
const copiedKind = ref<'clinician' | 'patient' | null>(null)
let copiedTimer: ReturnType<typeof setTimeout> | undefined

onBeforeUnmount(() => {
  if (copiedTimer) clearTimeout(copiedTimer)
})

const sourceLineText = computed(() => {
  if (props.visit.narrative_source === 'llm') {
    return 'Sumber narasi: Gemini'
  }
  if (props.visit.narrative_source === 'template_fallback') {
    return 'Sumber narasi: templat sistem'
  }
  return 'Sumber narasi: belum tersedia'
})

function selectTab(tab: 'clinician' | 'patient', moveFocus = false) {
  activeTab.value = tab
  if (!moveFocus) return
  nextTick(() => {
    if (tab === 'clinician') tabClinRef.value?.focus()
    else tabPatRef.value?.focus()
  })
}

function onTabKeydown(e: KeyboardEvent, current: 'clinician' | 'patient') {
  if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
    e.preventDefault()
    selectTab(current === 'clinician' ? 'patient' : 'clinician', true)
  } else if (e.key === 'Home') {
    e.preventDefault()
    selectTab('clinician', true)
  } else if (e.key === 'End') {
    e.preventDefault()
    selectTab('patient', true)
  }
}

async function copyNarrative(
  kind: 'clinician' | 'patient',
  text: string | null | undefined,
  successMsg: string,
) {
  if (!text) return
  const copied = await copyTextToClipboard(text)
  if (copied) {
    copiedKind.value = kind
    if (copiedTimer) clearTimeout(copiedTimer)
    copiedTimer = setTimeout(() => {
      copiedKind.value = null
    }, 2000)
  }
  emit('notify', copied ? successMsg : 'Gagal menyalin otomatis. Silakan sorot teks lalu salin manual.')
}
</script>

<template>
  <section v-if="!isBaseline" id="tabsCard" class="panel tabs-card" aria-label="Narasi hasil pemeriksaan">
    <div class="tablist" role="tablist" aria-label="Narasi hasil pemeriksaan">
      <button
        id="tab-catatan"
        ref="tabClinRef"
        class="tab"
        role="tab"
        type="button"
        aria-controls="panel-catatan"
        :aria-selected="activeTab === 'clinician'"
        :tabindex="activeTab === 'clinician' ? 0 : -1"
        @click="selectTab('clinician')"
        @keydown="onTabKeydown($event, 'clinician')"
      >
        Catatan Klinis
      </button>
      <button
        id="tab-pasien"
        ref="tabPatRef"
        class="tab"
        role="tab"
        type="button"
        aria-controls="panel-pasien"
        :aria-selected="activeTab === 'patient'"
        :tabindex="activeTab === 'patient' ? 0 : -1"
        @click="selectTab('patient')"
        @keydown="onTabKeydown($event, 'patient')"
      >
        Penjelasan untuk Pasien
      </button>
    </div>

    <div
      id="panel-catatan"
      class="tabpanel"
      role="tabpanel"
      aria-labelledby="tab-catatan"
      :hidden="activeTab !== 'clinician'"
    >
      <p v-if="visit.clinician_notes" id="clinicianNotesText" class="narr-body">
        {{ visit.clinician_notes }}
      </p>
      <p v-else id="clinicianNotesEmpty" class="narr-empty">
        Catatan klinis belum tersedia untuk kunjungan ini.
      </p>

      <div v-if="visit.clinician_notes" class="copy-row">
        <button
          id="btnCopyClinician"
          class="btn btn-secondary btn-sm"
          :class="{ 'is-copied': copiedKind === 'clinician' }"
          type="button"
          @click="copyNarrative('clinician', visit.clinician_notes, 'Catatan klinis disalin ke papan klip.')"
        >
          {{ copiedKind === 'clinician' ? '✓ Tersalin' : 'Salin Catatan Klinis' }}
        </button>
      </div>
    </div>

    <div
      id="panel-pasien"
      class="tabpanel"
      role="tabpanel"
      aria-labelledby="tab-pasien"
      :hidden="activeTab !== 'patient'"
    >
      <p v-if="visit.patient_narrative" id="patientNarrativeText" class="narr-body">
        {{ visit.patient_narrative }}
      </p>
      <p v-else id="patientNarrativeEmpty" class="narr-empty">
        Penjelasan untuk pasien belum tersedia untuk kunjungan ini.
      </p>

      <div id="staticWoundCareGuide" class="care-guide">
        <b>Panduan Umum Perawatan Luka</b>
        <p>
          Jaga balutan luka tetap bersih dan kering, kurangi tumpuan atau tekanan berlebih pada area
          ulkus, serta patuhi jadwal kontrol rutin bersama perawat atau dokter.
        </p>
      </div>

      <div v-if="visit.patient_narrative" class="copy-row">
        <button
          id="btnCopyPatient"
          class="btn btn-secondary btn-sm"
          :class="{ 'is-copied': copiedKind === 'patient' }"
          type="button"
          @click="copyNarrative('patient', visit.patient_narrative, 'Penjelasan untuk pasien disalin ke papan klip.')"
        >
          {{ copiedKind === 'patient' ? '✓ Tersalin' : 'Salin Penjelasan Pasien' }}
        </button>
      </div>
    </div>

    <p id="narrativeSourceLine" class="source-muted">{{ sourceLineText }}</p>
  </section>
</template>

<style scoped>
.panel {
  background: #ffffff;
  border: 1px solid var(--border);
  border-radius: 22px;
  box-shadow: 0 6px 18px -12px rgba(35, 33, 30, 0.1);
}
.tabs-card { margin-top: 20px; overflow: hidden; padding-top: 16px; }
.tablist {
  display: inline-flex;
  gap: 4px;
  margin: 0 22px;
  padding: 4px;
  border: 0;
  border-radius: 999px;
  background: rgba(226, 242, 238, 0.85);
  flex-wrap: wrap;
}
.tab {
  font: inherit;
  font-size: 13.5px;
  font-weight: 500;
  color: var(--text-2);
  background: transparent;
  border: 0;
  border-radius: 999px;
  padding: 0 18px;
  margin-bottom: 0;
  cursor: pointer;
  min-height: 44px;
  transition:
    background-color var(--dur),
    color var(--dur);
}
.tab:hover { color: var(--navy); }
.tab[aria-selected='true'] {
  color: var(--navy);
  font-weight: 600;
  background: #ffffff;
}
.tabpanel { padding: 18px 22px 16px; }
.tabpanel:not([hidden]) {
  animation: tab-panel-in 200ms cubic-bezier(0.2, 0, 0, 1) backwards;
}
@keyframes tab-panel-in {
  from { opacity: 0; transform: translateY(4px); }
  to { opacity: 1; transform: none; }
}
.narr-body { margin: 0; font-size: 15px; line-height: 1.75; color: var(--text); max-width: 66ch; white-space: pre-line; }
.narr-empty { margin: 0; font-size: 14px; color: var(--muted); font-style: italic; }
.care-guide {
  margin-top: 16px; padding: 14px 16px; background: rgba(232, 246, 243, 0.65);
  border: 0; border-radius: 14px; max-width: 66ch;
}
.care-guide b { display: block; font-size: 13.5px; color: var(--navy); margin-bottom: 4px; }
.care-guide p { margin: 0; font-size: 13.5px; line-height: 1.6; color: var(--text-2); }
.copy-row { margin-top: 14px; }
.btn {
  display: inline-flex; align-items: center; justify-content: center;
  min-height: 44px; min-width: 44px; padding: 0 16px; font: inherit; font-size: 13.5px; font-weight: 600;
  border-radius: 999px; border: 0; background: #ebf2ee;
  color: var(--teal); cursor: pointer;
  transition: background-color 160ms, color 160ms, transform 100ms ease;
}
.btn:hover { background: var(--teal); color: #ffffff; }
.btn:active { transform: scale(0.97); }
.btn.is-copied { background: var(--teal); color: #ffffff; }
.source-muted {
  margin: 0 22px 18px;
  padding-top: 12px;
  border-top: 1px solid var(--border);
  font-size: 14px;
  color: var(--muted);
}
@media (max-width: 760px) {
  .tablist {
    display: grid;
    grid-template-columns: 1fr 1fr;
    width: calc(100% - 32px);
    margin: 0 16px;
    padding: 4px;
    gap: 4px;
  }
  .tab {
    padding: 0 8px;
    font-size: 12.5px;
    white-space: nowrap;
    text-align: center;
  }
  .tabpanel { padding: 16px 16px 14px; }
  .source-muted { margin: 0 16px 16px; }
}
@media (prefers-reduced-motion: reduce) {
  .tabpanel:not([hidden]) { animation: none; }
  .tab { transition: none; }
}
</style>
