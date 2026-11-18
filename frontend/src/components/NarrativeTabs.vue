<script setup lang="ts">
import { computed, nextTick, ref } from 'vue'
import type { VisitRecord } from '@/types/patient'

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

async function copyNarrative(text: string | null | undefined, successMsg: string) {
  if (!text) return
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text)
      emit('notify', successMsg)
      return
    }
  } catch {
    // Gunakan fallback di bawah bila Clipboard API tidak tersedia di konteks browser
  }
  emit('notify', 'Gagal menyalin otomatis. Silakan sorot teks lalu salin manual.')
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
          type="button"
          @click="copyNarrative(visit.clinician_notes, 'Catatan klinis disalin ke papan klip.')"
        >
          Salin Catatan Klinis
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
          type="button"
          @click="copyNarrative(visit.patient_narrative, 'Penjelasan untuk pasien disalin ke papan klip.')"
        >
          Salin Penjelasan Pasien
        </button>
      </div>
    </div>

    <p id="narrativeSourceLine" class="source-muted">{{ sourceLineText }}</p>
  </section>
</template>

<style scoped>
.panel { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); }
.tabs-card { margin-top: 24px; overflow: hidden; }
.tablist { display: flex; gap: 24px; padding: 0 22px; border-bottom: 1px solid var(--border); flex-wrap: wrap; }
.tab {
  font: inherit; font-size: 15px; color: var(--text-2); background: none; border: 0;
  padding: 14px 2px; margin-bottom: -1px; border-bottom: 2px solid transparent;
  cursor: pointer; min-height: 48px; transition: color var(--dur), border-color var(--dur);
}
.tab:hover { color: var(--navy); }
.tab[aria-selected='true'] { color: var(--navy); font-weight: 650; border-bottom-color: var(--teal); }
.tabpanel { padding: 20px 22px 16px; }
.tabpanel:not([hidden]) {
  animation: tab-panel-in 200ms cubic-bezier(0.2, 0, 0, 1) backwards;
}
@keyframes tab-panel-in {
  from { opacity: 0; transform: translateY(4px); }
  to { opacity: 1; transform: none; }
}
.narr-body { margin: 0; font-size: 15px; line-height: 1.75; color: var(--text); max-width: 880px; white-space: pre-line; }
.narr-empty { margin: 0; font-size: 14px; color: var(--muted); font-style: italic; }
.care-guide {
  margin-top: 14px; padding: 12px 14px; background: var(--teal-soft);
  border: 1px solid #bfdcdc; border-radius: 8px; max-width: 880px;
}
.care-guide b { display: block; font-size: 14px; color: var(--navy); margin-bottom: 4px; }
.care-guide p { margin: 0; font-size: 14px; line-height: 1.6; color: var(--text-2); }
.copy-row { margin-top: 14px; }
.btn {
  display: inline-flex; align-items: center; justify-content: center;
  min-height: 40px; padding: 0 14px; font: inherit; font-size: 14px; font-weight: 600;
  border-radius: 6px; border: 1px solid var(--border-strong); background: var(--surface);
  color: var(--navy); cursor: pointer;
}
.btn:hover { border-color: var(--navy); background: var(--bg); }
.source-muted {
  margin: 0 22px 18px;
  padding-top: 12px;
  border-top: 1px solid var(--border);
  font-size: 14px;
  color: var(--muted);
}
@media (max-width: 760px) {
  .tablist { padding: 0 16px; gap: 16px; }
  .tabpanel { padding: 16px 16px 14px; }
  .source-muted { margin: 0 16px 16px; }
}
@media (prefers-reduced-motion: reduce) {
  .tabpanel:not([hidden]) { animation: none; }
  .tab { transition: none; }
}
</style>
