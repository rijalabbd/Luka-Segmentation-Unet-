<script setup lang="ts">
import { nextTick, ref, watch } from 'vue'

interface Props {
  showSave: boolean
  showDiscard: boolean
  saveDescription: string
  visitNumber: number
  isConfirming: boolean
  isDiscarding: boolean
  saveError: string
  discardError: string
  requireZeroAreaConfirm?: boolean
  hasUnsavedCalibration?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  requireZeroAreaConfirm: false,
  hasUnsavedCalibration: false,
})

const emit = defineEmits<{
  close: []
  confirmSave: []
  confirmDiscard: []
}>()

const saveConfirmRef = ref<HTMLButtonElement | null>(null)
const confirmZeroCheckRef = ref<HTMLInputElement | null>(null)
const discardCancelRef = ref<HTMLButtonElement | null>(null)
const zeroAreaConfirmed = ref(false)

watch(
  () => props.showSave,
  (open) => {
    if (open) {
      zeroAreaConfirmed.value = false
      nextTick(() => {
        if (props.requireZeroAreaConfirm) {
          confirmZeroCheckRef.value?.focus()
        } else {
          saveConfirmRef.value?.focus()
        }
      })
    }
  },
)

watch(
  () => props.showDiscard,
  (open) => {
    if (open) nextTick(() => discardCancelRef.value?.focus())
  },
)
</script>

<template>
  <Transition name="modal-fade">
    <div
      v-if="showSave"
      id="mSave"
      class="modal-back"
      @click.self="emit('close')"
      @keydown.esc="emit('close')"
    >
      <div
        class="modal"
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="ms-t"
        aria-describedby="ms-d"
      >
        <h2 id="ms-t">Simpan hasil pemeriksaan?</h2>
        <p id="ms-d">{{ saveDescription }}</p>
        <div v-if="hasUnsavedCalibration" id="unsavedCalibWarn" class="modal-warn amber" role="note">
          <strong>Kalibrasi penggaris belum diterapkan.</strong>
          <span>
            Tekan Batal lalu pilih Terapkan jika ingin menyimpan dalam cm², atau lanjutkan tanpa
            menerapkan perubahan penggaris tersebut.
          </span>
        </div>
        <div v-if="requireZeroAreaConfirm" id="zeroAreaWarn" class="modal-warn error" role="note">
          <strong>Area luka tercatat 0,0% (0 piksel)</strong>
          <span>
            Pastikan foto sudah fokus dan tidak terpotong sebelum menyimpan hasil ini ke riwayat.
          </span>
          <label class="zero-check" for="confirmZeroAreaCheck">
            <input
              id="confirmZeroAreaCheck"
              ref="confirmZeroCheckRef"
              v-model="zeroAreaConfirmed"
              type="checkbox"
              :disabled="isConfirming"
            />
            <span>
              Saya sudah memeriksa foto dan yakin tidak ada area luka yang terlihat (0,0%).
            </span>
          </label>
        </div>
        <p v-if="isConfirming" class="confirm-progress-note" role="status">
          <span class="modal-spinner" aria-hidden="true"></span>
          <span>Sedang menghitung perubahan luas dan menyusun ringkasan otomatis. Mohon tunggu sebentar...</span>
        </p>
        <p v-if="saveError" id="saveErr" class="err" role="alert">{{ saveError }}</p>
        <div class="btns">
          <button class="btn btn-secondary" type="button" :disabled="isConfirming" @click="emit('close')">
            Batal
          </button>
          <button
            id="doSave"
            ref="saveConfirmRef"
            class="btn btn-primary"
            type="button"
            :disabled="isConfirming || (requireZeroAreaConfirm && !zeroAreaConfirmed)"
            @click="emit('confirmSave')"
          >
            {{ isConfirming ? 'Menyimpan & menyusun narasi...' : 'Konfirmasi dan Simpan' }}
          </button>
        </div>
      </div>
    </div>
  </Transition>

  <Transition name="modal-fade">
    <div
      v-if="showDiscard"
      id="mDiscard"
      class="modal-back"
      @click.self="emit('close')"
      @keydown.esc="emit('close')"
    >
      <div
        class="modal"
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="md-t"
        aria-describedby="md-d"
      >
        <h2 id="md-t">Foto ulang pemeriksaan?</h2>
        <p id="md-d">
          Pemeriksaan ke-{{ visitNumber }} belum tersimpan dan akan dihapus, termasuk kalibrasi
          penggaris jika ada. Anda akan kembali ke halaman Unggah Foto.
        </p>
        <p v-if="discardError" class="err" role="alert">{{ discardError }}</p>
        <div class="btns">
          <button
            ref="discardCancelRef"
            class="btn btn-secondary"
            type="button"
            :disabled="isDiscarding"
            @click="emit('close')"
          >
            Batal
          </button>
          <button
            id="doDiscard"
            class="btn btn-danger"
            type="button"
            :disabled="isDiscarding"
            @click="emit('confirmDiscard')"
          >
            {{ isDiscarding ? 'Menghapus...' : 'Hapus dan Foto Ulang' }}
          </button>
        </div>
      </div>
    </div>
  </Transition>
</template>

<style scoped>
.modal-back { position: fixed; inset: 0; background: rgba(35, 33, 30, 0.4); display: grid; place-items: center; padding: 16px; z-index: 50; }
.modal { background: #fdfbf7; border: 1px solid var(--border); border-radius: 20px; max-width: 480px; width: 100%; padding: 24px 24px 20px; box-shadow: 0 24px 56px -14px rgba(35, 33, 30, 0.2); }
.modal h2 { margin: 0 0 8px; font-size: 18px; color: var(--navy); }
.modal p { margin: 0; font-size: 14px; color: var(--text-2); line-height: 1.6; }
.modal-warn { margin-top: 14px; padding: 12px 14px; border-radius: 14px; font-size: 13.5px; line-height: 1.5; }
.modal-warn strong { display: block; font-size: 13.5px; margin-bottom: 4px; }
.modal-warn.amber { background: var(--amber-bg, #fbf2e3); color: #8a4a12; }
.modal-warn.error { background: var(--error-bg, #fbefed); color: #9e2e2b; }
.zero-check { display: flex; align-items: flex-start; gap: 10px; margin-top: 10px; min-height: 44px; padding-top: 6px; font-weight: 600; color: var(--navy); cursor: pointer; }
.zero-check input { width: 18px; height: 18px; margin-top: 2px; flex: none; accent-color: var(--teal); cursor: pointer; }
.modal .btns { display: flex; gap: 10px; justify-content: flex-end; margin-top: 20px; flex-wrap: wrap; }
.err { margin-top: 10px; font-size: 14px; color: var(--error); font-weight: 500; }
.confirm-progress-note { display: flex; align-items: center; gap: 10px; margin-top: 12px !important; padding: 10px 12px; border-radius: 12px; background: #ebf2ee; color: var(--teal) !important; font-size: 13px !important; font-weight: 500; line-height: 1.45 !important; }
.modal-spinner { width: 14px; height: 14px; flex: none; border-radius: 50%; border: 2px solid rgba(46, 94, 84, 0.25); border-top-color: var(--teal); animation: modal-spin 0.75s linear infinite; }
@keyframes modal-spin { to { transform: rotate(360deg); } }
.btn { display: inline-flex; align-items: center; justify-content: center; min-height: 44px; min-width: 44px; padding: 0 20px; font: inherit; font-size: 14px; font-weight: 600; border-radius: 999px; border: 1px solid transparent; cursor: pointer; transition: background-color 150ms, border-color 150ms, color 150ms, transform 100ms cubic-bezier(0.2, 0, 0, 1); }
.btn:active:not(:disabled) { transform: scale(0.98); }
.btn:disabled { background: #ebe4d8; color: #4e4942; border-color: #cec3b2; cursor: not-allowed; }
.btn-primary { background: var(--teal); color: #fff; }
.btn-primary:hover:not(:disabled) { background: var(--teal-hover, #244c44); }
.btn-secondary { background: #ffffff; color: var(--navy); border-color: var(--border-strong); }
.btn-secondary:hover:not(:disabled) { border-color: var(--teal); color: var(--teal); background: #ffffff; }
.btn-danger { background: var(--error); color: #fff; }
.btn-danger:hover:not(:disabled) { background: #9e2e2b; }
.modal-fade-enter-active { transition: opacity 200ms cubic-bezier(0.2, 0, 0, 1); }
.modal-fade-leave-active { transition: opacity 140ms cubic-bezier(0.4, 0, 1, 1); }
.modal-fade-enter-from,
.modal-fade-leave-to { opacity: 0; }
.modal-fade-enter-active .modal { transition: transform 220ms cubic-bezier(0.2, 0, 0, 1), opacity 200ms cubic-bezier(0.2, 0, 0, 1); }
.modal-fade-leave-active .modal { transition: transform 140ms cubic-bezier(0.4, 0, 1, 1), opacity 140ms cubic-bezier(0.4, 0, 1, 1); }
.modal-fade-enter-from .modal { transform: scale(0.95) translateY(8px); opacity: 0; }
.modal-fade-leave-to .modal { transform: scale(0.97); opacity: 0; }
@media (max-width: 760px) { .modal .btns { flex-direction: column-reverse; } .modal .btns .btn { width: 100%; } }
@media (prefers-reduced-motion: reduce) {
  .modal-fade-enter-active,
  .modal-fade-leave-active,
  .modal-fade-enter-active .modal,
  .modal-fade-leave-active .modal,
  .btn { transition: none; }
}
</style>
