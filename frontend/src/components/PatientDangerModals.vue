<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import type { PatientSummary, VisitRecord } from '@/types/patient'
import { formatDateID } from '@/utils/formatters'

interface Props {
  patient: PatientSummary
  visitToDelete: VisitRecord | null
  previousVisit: VisitRecord | null
  visitCount: number
  showPatientModal: boolean
  isDeletingVisit: boolean
  isDeletingPatient: boolean
  visitError: string
  patientError: string
}

const props = defineProps<Props>()

const emit = defineEmits<{
  close: []
  confirmDeleteVisit: []
  confirmDeletePatient: []
}>()

const visitModalRef = ref<HTMLDivElement | null>(null)
const patientModalRef = ref<HTMLDivElement | null>(null)
const visitCancelBtnRef = ref<HTMLButtonElement | null>(null)
const confirmRmInputRef = ref<HTMLInputElement | null>(null)
const confirmRmText = ref('')

const isRmMatch = computed(
  () => confirmRmText.value.trim().toUpperCase() === props.patient.id.toUpperCase(),
)

const confirmHint = computed(() => {
  const trimmed = confirmRmText.value.trim()
  if (!trimmed) {
    return 'Tombol aktif setelah kode diketik dengan benar.'
  }
  if (isRmMatch.value) {
    return 'Kode sesuai. Tombol hapus kini aktif.'
  }
  return `Kode belum sesuai. Ketik ${props.patient.id} persis seperti tertera.`
})

const visitNum = computed(() =>
  props.visitToDelete ? props.visitToDelete.visit_index ?? props.visitCount : 0,
)

const visitDateText = computed(() =>
  props.visitToDelete ? formatDateID(props.visitToDelete.visit_date) : '',
)

const prevVisitNote = computed(() => {
  if (props.previousVisit) {
    const prevNum = props.previousVisit.visit_index ?? Math.max(1, props.visitCount - 1)
    return `Setelah dihapus, Kunjungan ke-${prevNum} menjadi kunjungan terakhir.`
  }
  return 'Ini kunjungan pertama. Setelah dihapus, pasien ini belum punya kunjungan.'
})

function handleDialogKeydown(e: KeyboardEvent, container: HTMLDivElement | null) {
  if (e.key === 'Escape') {
    e.preventDefault()
    emit('close')
    return
  }
  if (e.key !== 'Tab' || !container) return
  const focusables = Array.from(
    container.querySelectorAll<HTMLElement>(
      'button:not(:disabled), input:not(:disabled), [href], select:not(:disabled)',
    ),
  )
  if (focusables.length === 0) return
  const idx = focusables.indexOf(document.activeElement as HTMLElement)
  if (e.shiftKey && idx <= 0) {
    e.preventDefault()
    focusables[focusables.length - 1]?.focus()
  } else if (!e.shiftKey && idx === focusables.length - 1) {
    e.preventDefault()
    focusables[0]?.focus()
  }
}

watch(
  () => props.visitToDelete,
  (val) => {
    if (val) {
      nextTick(() => visitCancelBtnRef.value?.focus())
    }
  },
)

watch(
  () => props.showPatientModal,
  (open) => {
    if (open) {
      confirmRmText.value = ''
      nextTick(() => confirmRmInputRef.value?.focus())
    }
  },
)
</script>

<template>
  <Transition name="modal-fade">
    <div
      v-if="visitToDelete"
      id="mVisit"
      class="modal-back"
      @click.self="emit('close')"
      @keydown="handleDialogKeydown($event, visitModalRef)"
    >
      <div
        ref="visitModalRef"
        class="modal"
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="mv-t"
        aria-describedby="mv-d"
      >
        <h2 id="mv-t">Hapus Kunjungan Terakhir?</h2>
        <p id="mv-d">
          Kunjungan ke-{{ visitNum }} ({{ visitDateText }}) milik
          <template v-if="patient.nama">
            {{ patient.nama }} (<span class="rm-nowrap">{{ patient.id }}</span>)
          </template>
          <template v-else>
            pasien <span class="rm-nowrap">{{ patient.id }}</span>
          </template>
          akan dihapus permanen, beserta foto dan hasil pengukurannya.
        </p>
        <p id="mv-log" class="log-note">{{ prevVisitNote }}</p>
        <p v-if="visitError" id="visitDeleteErr" class="err" role="alert">{{ visitError }}</p>
        <div class="btns">
          <button
            ref="visitCancelBtnRef"
            class="btn btn-secondary"
            type="button"
            :disabled="isDeletingVisit"
            @click="emit('close')"
          >
            Batal
          </button>
          <button
            id="doDeleteVisit"
            class="btn btn-danger"
            type="button"
            :disabled="isDeletingVisit"
            @click="emit('confirmDeleteVisit')"
          >
            {{ isDeletingVisit ? 'Menghapus...' : 'Hapus Kunjungan' }}
          </button>
        </div>
      </div>
    </div>
  </Transition>

  <Transition name="modal-fade">
    <div
      v-if="showPatientModal"
      id="mPatient"
      class="modal-back"
      @click.self="emit('close')"
      @keydown="handleDialogKeydown($event, patientModalRef)"
    >
      <div
        ref="patientModalRef"
        class="modal"
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="mp-t"
        aria-describedby="mp-d"
      >
        <h2 id="mp-t">
          Hapus Seluruh Data Pasien <span class="rm-nowrap">{{ patient.id }}</span>?
        </h2>
        <p id="mp-d">
          Data
          <template v-if="patient.nama">
            {{ patient.nama }} (<span class="rm-nowrap">{{ patient.id }}</span>)
          </template>
          <template v-else>
            pasien <span class="rm-nowrap">{{ patient.id }}</span>
          </template>
          beserta {{ visitCount }} kunjungan, semua foto luka, dan hasil pengukurannya akan dihapus permanen.
        </p>
        <p class="warn-box">Tidak bisa dibatalkan.</p>

        <div class="field">
          <label for="confirmRM">
            Ketik <b class="mono rm-nowrap">{{ patient.id }}</b> untuk melanjutkan
          </label>
          <input
            id="confirmRM"
            ref="confirmRmInputRef"
            v-model="confirmRmText"
            class="control mono"
            type="text"
            autocomplete="off"
            autocapitalize="characters"
            spellcheck="false"
            :placeholder="patient.id"
            :disabled="isDeletingPatient"
            :aria-invalid="Boolean(confirmRmText.trim() && !isRmMatch)"
            aria-describedby="confirm-hint"
            @keydown.enter="isRmMatch && !isDeletingPatient && emit('confirmDeletePatient')"
          />
          <p id="confirm-hint" class="hint" role="status" aria-live="polite">{{ confirmHint }}</p>
        </div>

        <p v-if="patientError" id="patientDeleteErr" class="err" role="alert">{{ patientError }}</p>

        <div class="btns">
          <button
            class="btn btn-secondary"
            type="button"
            :disabled="isDeletingPatient"
            @click="emit('close')"
          >
            Batal
          </button>
          <button
            id="doDeletePatient"
            class="btn btn-danger"
            type="button"
            :disabled="!isRmMatch || isDeletingPatient"
            @click="emit('confirmDeletePatient')"
          >
            {{ isDeletingPatient ? 'Menghapus Pasien...' : 'Hapus Pasien Permanen' }}
          </button>
        </div>
      </div>
    </div>
  </Transition>
</template>

<style scoped>
.modal-back {
  position: fixed;
  inset: 0;
  background: rgba(35, 33, 30, 0.42);
  -webkit-backdrop-filter: blur(6px);
  backdrop-filter: blur(6px);
  display: grid;
  place-items: center;
  padding: 16px;
  z-index: 50;
  overflow: auto;
}
.modal {
  background: #fdfbf7;
  -webkit-backdrop-filter: blur(18px) saturate(1.4);
  backdrop-filter: blur(18px) saturate(1.4);
  border: 1px solid var(--border);
  border-radius: 22px;
  width: min(calc(100vw - 32px), 480px);
  max-width: 100%;
  box-sizing: border-box;
  padding: 22px 22px 20px;
  box-shadow: 0 22px 54px -14px rgba(35, 33, 30, 0.2);
}
.modal h2 {
  margin: 0 0 8px;
  font-size: 18px;
  font-weight: 700;
  color: var(--navy);
  line-height: 1.3;
  overflow-wrap: anywhere;
}
.modal p {
  margin: 0;
  font-size: 14px;
  color: var(--text-2);
  line-height: 1.55;
  overflow-wrap: anywhere;
}
.rm-nowrap {
  white-space: nowrap;
}
.log-note {
  margin-top: 12px !important;
  padding: 10px 14px;
  font-size: 13px !important;
  background: var(--teal-soft);
  border: 0;
  border-radius: 12px;
}
.warn-box {
  margin-top: 12px !important;
  padding: 10px 14px;
  font-size: 13px !important;
  font-weight: 600;
  background: var(--error-bg);
  border: 0;
  border-radius: 12px;
  color: var(--error) !important;
}
.field {
  margin-top: 14px;
}
.field label {
  display: block;
  font-size: 14px;
  font-weight: 600;
  color: var(--text);
  margin-bottom: 6px;
}
.mono {
  font-family: var(--mono);
  letter-spacing: 0.02em;
}
.control {
  width: 100%;
  min-height: 44px;
  padding: 0 14px;
  font: inherit;
  font-size: 14px;
  color: var(--text);
  background: #fff;
  border: 1px solid #7a7165;
  border-radius: 12px;
  box-sizing: border-box;
}
.control:focus {
  outline: none;
  border-color: var(--teal);
  box-shadow: 0 0 0 3px rgba(46, 94, 84, 0.18);
}
.control[aria-invalid='true'] {
  border-color: var(--error);
}
.hint {
  margin: 6px 0 0 !important;
  font-size: 13px !important;
  color: var(--text-2) !important;
}
.err {
  margin: 10px 0 0 !important;
  font-size: 13px !important;
  color: var(--error) !important;
  font-weight: 600;
}
.btns {
  display: flex;
  gap: 10px;
  justify-content: flex-end;
  margin-top: 18px;
  flex-wrap: wrap;
}
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 44px;
  min-width: 44px;
  padding: 0 18px;
  font: inherit;
  font-size: 14px;
  font-weight: 600;
  border-radius: 999px;
  border: 1px solid transparent;
  cursor: pointer;
  transition:
    background-color 150ms,
    border-color 150ms,
    transform 100ms cubic-bezier(0.2, 0, 0, 1);
}
.btn:active:not(:disabled) {
  transform: scale(0.98);
}
.btn:focus {
  outline: 2px solid var(--navy);
  outline-offset: 2px;
}
.btn-secondary {
  background: var(--surface);
  color: var(--navy);
  border-color: var(--border-strong);
}
.btn-secondary:hover:not(:disabled) {
  border-color: var(--navy);
  background: var(--bg);
}
.btn-danger {
  background: var(--error);
  color: #fff;
}
.btn-danger:hover:not(:disabled) {
  background: #9e2e2b;
}
.btn-danger:disabled,
.btn-secondary:disabled {
  background: #ebe4d8;
  color: #6e685f;
  border-color: #cec3b2;
  cursor: not-allowed;
}
.modal-fade-enter-active {
  transition: opacity 200ms cubic-bezier(0.2, 0, 0, 1);
}
.modal-fade-leave-active {
  transition: opacity 140ms cubic-bezier(0.4, 0, 1, 1);
}
.modal-fade-enter-from,
.modal-fade-leave-to {
  opacity: 0;
}
.modal-fade-enter-active .modal {
  transition: transform 220ms cubic-bezier(0.2, 0, 0, 1), opacity 200ms cubic-bezier(0.2, 0, 0, 1);
}
.modal-fade-leave-active .modal {
  transition: transform 140ms cubic-bezier(0.4, 0, 1, 1), opacity 140ms cubic-bezier(0.4, 0, 1, 1);
}
.modal-fade-enter-from .modal {
  transform: scale(0.95) translateY(8px);
  opacity: 0;
}
.modal-fade-leave-to .modal {
  transform: scale(0.97);
  opacity: 0;
}
@media (max-width: 760px) {
  .btns {
    flex-direction: column-reverse;
  }
  .btns .btn {
    width: 100%;
  }
}
@media (prefers-reduced-motion: reduce) {
  .modal-fade-enter-active,
  .modal-fade-leave-active,
  .modal-fade-enter-active .modal,
  .modal-fade-leave-active .modal,
  .btn {
    transition: none;
  }
}
</style>
