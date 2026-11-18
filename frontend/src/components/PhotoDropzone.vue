<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import CameraCapture from '@/components/CameraCapture.vue';
import { COARSE_POINTER_QUERY, isCoarsePointerDevice } from '@/utils/touchDevice';

const MOBILE_WIDTH_QUERY = '(max-width: 759px)';

const props = defineProps<{
  error?: string;
  showSampleButton?: boolean;
  refImageUrl?: string | null;
  refLabel?: string;
  isFollowUp?: boolean;
}>();

const emit = defineEmits<{
  (e: 'select', file: File): void;
  (e: 'sample'): void;
}>();

const fileInputRef = ref<HTMLInputElement | null>(null);
const cameraInputRef = ref<HTMLInputElement | null>(null);
const isDragging = ref(false);
const isTouchDevice = ref(isCoarsePointerDevice());
const isNarrowViewport = ref(
  typeof window !== 'undefined' && typeof window.matchMedia === 'function'
    ? Boolean(window.matchMedia(MOBILE_WIDTH_QUERY)?.matches)
    : false,
);
const isMobileMode = computed(() => isTouchDevice.value || isNarrowViewport.value);
const showCamera = ref(false);
const fallbackNotice = ref('');
const isDemoSampleVisible = computed(
  () => Boolean(props.showSampleButton) && String(import.meta.env.VITE_DEMO_MODE || '').toLowerCase() === 'true',
);

let pointerMql: MediaQueryList | null = null;
let widthMql: MediaQueryList | null = null;

function handlePointerMediaChange(event: MediaQueryListEvent) {
  isTouchDevice.value = event.matches;
}

function handleWidthMediaChange(event: MediaQueryListEvent) {
  isNarrowViewport.value = event.matches;
}

onMounted(() => {
  if (typeof window !== 'undefined' && typeof window.matchMedia === 'function') {
    pointerMql = window.matchMedia(COARSE_POINTER_QUERY);
    isTouchDevice.value = Boolean(pointerMql?.matches);
    pointerMql?.addEventListener?.('change', handlePointerMediaChange);

    widthMql = window.matchMedia(MOBILE_WIDTH_QUERY);
    isNarrowViewport.value = Boolean(widthMql?.matches);
    widthMql?.addEventListener?.('change', handleWidthMediaChange);
  }
});

onBeforeUnmount(() => {
  pointerMql?.removeEventListener?.('change', handlePointerMediaChange);
  widthMql?.removeEventListener?.('change', handleWidthMediaChange);
  pointerMql = null;
  widthMql = null;
});

function canUseLiveCamera(): boolean {
  if (typeof window === 'undefined' || typeof navigator === 'undefined') return false;
  return Boolean(window.isSecureContext && navigator.mediaDevices?.getUserMedia);
}

function onTakePhoto() {
  if (canUseLiveCamera()) {
    fallbackNotice.value = '';
    showCamera.value = true;
    return;
  }
  if (props.isFollowUp) {
    fallbackNotice.value =
      'Bayangan foto awal hanya tersedia lewat HTTPS. Memakai kamera bawaan ponsel.';
  } else {
    fallbackNotice.value = '';
  }
  cameraInputRef.value?.click();
}

function handleCameraCapture(file: File) {
  showCamera.value = false;
  fallbackNotice.value = '';
  emit('select', file);
}

function handleCameraCancel() {
  showCamera.value = false;
}

function handleCameraFallback(reason: string) {
  showCamera.value = false;
  fallbackNotice.value = reason;
  cameraInputRef.value?.click();
}

function openPicker() {
  fileInputRef.value?.click();
}

function handleFileChange(event: Event) {
  const target = event.target as HTMLInputElement;
  const file = target.files?.[0];
  if (file) {
    emit('select', file);
  }
  target.value = '';
}

function handleDragOver(event: DragEvent) {
  if (isTouchDevice.value) return;
  event.preventDefault();
  isDragging.value = true;
}

function handleDragLeave() {
  isDragging.value = false;
}

function handleDrop(event: DragEvent) {
  if (isTouchDevice.value) return;
  event.preventDefault();
  isDragging.value = false;
  const file = event.dataTransfer?.files?.[0];
  if (file) {
    emit('select', file);
  }
}
</script>

<template>
  <div class="drop-wrap">
    <button
      v-if="isMobileMode"
      id="take-photo"
      type="button"
      class="btn btn-primary btn-camera-main"
      @click="onTakePhoto"
    >
      Ambil foto dengan kamera
    </button>

    <div
      id="drop"
      class="drop"
      :class="{ dragging: isDragging }"
      @dragover="handleDragOver"
      @dragleave="handleDragLeave"
      @drop="handleDrop"
    >
      <input
        id="file-camera"
        ref="cameraInputRef"
        type="file"
        accept="image/jpeg,image/png"
        capture="environment"
        class="sr-only"
        @change="handleFileChange"
      />
      <input
        id="file"
        ref="fileInputRef"
        type="file"
        accept="image/jpeg,image/png"
        class="sr-only"
        @change="handleFileChange"
      />

      <p v-if="!isMobileMode" class="drop-title">
        Seret foto luka ke sini atau pilih dari perangkat
      </p>

      <div class="drop-actions">
        <button id="pick" type="button" class="btn btn-secondary" @click="openPicker">
          {{ isMobileMode ? 'Pilih foto dari galeri' : 'Pilih Foto' }}
        </button>

        <button
          v-if="isDemoSampleVisible"
          id="sample"
          type="button"
          class="btn btn-ghost"
          @click="emit('sample')"
        >
          Pakai foto sampel (mode demo)
        </button>
      </div>

      <p class="drop-hint">JPG atau PNG, maksimal 10 MB.</p>
      <p v-if="fallbackNotice" id="cam-fallback-note" class="fallback-note" role="status">
        {{ fallbackNotice }}
      </p>
    </div>
    <p v-if="error" id="ferr" class="error" role="alert">{{ error }}</p>

    <Transition name="cam-fade">
      <CameraCapture
        v-if="showCamera"
        :ref-image-url="refImageUrl"
        :ref-label="refLabel"
        @capture="handleCameraCapture"
        @cancel="handleCameraCancel"
        @fallback="handleCameraFallback"
      />
    </Transition>
  </div>
</template>

<style scoped>
.drop-wrap {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-width: 0;
  max-width: 100%;
  box-sizing: border-box;
}
.drop {
  flex: 1;
  min-height: 200px;
  min-width: 0;
  max-width: 100%;
  box-sizing: border-box;
  border: 2px dashed var(--border-strong);
  border-radius: 8px;
  background: var(--bg);
  padding: 20px 18px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  gap: 14px;
  transition:
    background-color var(--dur),
    border-color var(--dur),
    transform 100ms cubic-bezier(0.2, 0, 0, 1);
}
.btn:active:not(:disabled) {
  transform: scale(0.98);
}
.drop.dragging {
  border-color: var(--teal);
  background: var(--teal-soft);
}
.drop-title {
  margin: 0;
  font-size: 14.5px;
  font-weight: 600;
  color: var(--navy);
  max-width: 280px;
}
.drop-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 8px 12px;
  width: 100%;
}
.drop-hint {
  margin: 0;
  font-size: 12.5px;
  color: var(--text-muted);
}
.fallback-note {
  margin: 0;
  font-size: 12.5px;
  color: var(--text-2);
  max-width: 320px;
}
.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
}
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  min-height: 44px;
  min-width: 44px;
  padding: 0 18px;
  font: inherit;
  font-size: 14px;
  font-weight: 600;
  border-radius: var(--radius);
  border: 1px solid transparent;
  cursor: pointer;
  white-space: nowrap;
  transition:
    background-color var(--dur),
    border-color var(--dur),
    transform 100ms cubic-bezier(0.2, 0, 0, 1);
}
.btn:active:not(:disabled) {
  transform: scale(0.98);
}
.btn:focus-visible {
  outline: 2px solid var(--navy);
  outline-offset: 2px;
}
.btn-primary {
  background: var(--navy);
  color: #fff;
}
.btn-camera-main {
  width: 100%;
  margin-bottom: 10px;
}
.btn-primary:hover:not(:disabled) {
  background: var(--navy-hover);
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
.btn-ghost {
  background: none;
  color: var(--teal);
  padding: 0 10px;
}
.btn-ghost:hover {
  text-decoration: underline;
}
.error {
  margin: 10px 0 0;
  font-size: 13px;
  color: var(--error);
  font-weight: 500;
}
@media (min-width: 760px) {
  .drop {
    height: clamp(240px, 42vh, 380px);
  }
}
@media (max-width: 759px) {
  .drop {
    min-height: 112px;
    padding: 14px 12px;
    gap: 10px;
  }
  .drop-actions .btn {
    width: 100%;
    max-width: 100%;
    white-space: normal;
    text-align: center;
    box-sizing: border-box;
  }
}
.cam-fade-enter-active {
  transition: opacity 220ms cubic-bezier(0.2, 0, 0, 1);
}
.cam-fade-leave-active {
  transition: opacity 150ms cubic-bezier(0.4, 0, 1, 1);
}
.cam-fade-enter-from,
.cam-fade-leave-to {
  opacity: 0;
}
@media (prefers-reduced-motion: reduce) {
  .drop,
  .btn,
  .cam-fade-enter-active,
  .cam-fade-leave-active {
    transition: none;
  }
}
</style>
