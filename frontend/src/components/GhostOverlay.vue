<script setup lang="ts">
import { computed, ref } from 'vue';
import { clampGhostOpacity } from '@/composables/useGhostOpacity';
import { clampGhostPosition, clampGhostScale } from '@/utils/ghostTransform';

const props = defineProps<{
  previewUrl: string;
  fileName: string;
  fileSizeText: string;
  refImageUrl: string | null;
  ghostActive: boolean;
  ghostOpacity: number;
  ghostScale: number;
  ghostX: number;
  ghostY: number;
  disabled?: boolean;
}>();

const emit = defineEmits<{
  (e: 'replace'): void;
  (e: 'update:ghostX', value: number): void;
  (e: 'update:ghostY', value: number): void;
  (e: 'update:ghostScale', value: number): void;
}>();

const stackRef = ref<HTMLElement | null>(null);
const isDragging = ref(false);
let activePointerId: number | null = null;
let dragStartClientX = 0;
let dragStartClientY = 0;
let dragStartGhostX = 0;
let dragStartGhostY = 0;

const isInteractive = computed(() => props.ghostActive && Boolean(props.refImageUrl));

const ghostStyle = computed(() => ({
  opacity: clampGhostOpacity(props.ghostOpacity) / 100,
  transform: `translate(${props.ghostX}px, ${props.ghostY}px) scale(${props.ghostScale / 100})`,
  transformOrigin: 'center',
}));

function handlePointerDown(event: PointerEvent) {
  if (!isInteractive.value || !stackRef.value) return;
  if (event.button !== 0 && event.pointerType === 'mouse') return;
  isDragging.value = true;
  activePointerId = event.pointerId;
  dragStartClientX = event.clientX;
  dragStartClientY = event.clientY;
  dragStartGhostX = props.ghostX;
  dragStartGhostY = props.ghostY;
  try {
    stackRef.value.setPointerCapture(event.pointerId);
  } catch {
    // Ignore if synthetic event has no active pointer
  }
}

function handlePointerMove(event: PointerEvent) {
  if (!isDragging.value || !stackRef.value) return;
  if (activePointerId !== null && event.pointerId !== activePointerId) return;
  const rect = stackRef.value.getBoundingClientRect();
  const dx = event.clientX - dragStartClientX;
  const dy = event.clientY - dragStartClientY;
  const clamped = clampGhostPosition(
    dragStartGhostX + dx,
    dragStartGhostY + dy,
    rect.width,
    rect.height,
  );
  emit('update:ghostX', clamped.x);
  emit('update:ghostY', clamped.y);
}

function handlePointerEnd(event: PointerEvent) {
  if (!isDragging.value) return;
  isDragging.value = false;
  if (stackRef.value && activePointerId !== null) {
    try {
      if (stackRef.value.hasPointerCapture(event.pointerId)) {
        stackRef.value.releasePointerCapture(event.pointerId);
      }
    } catch {
      // Ignore synthetic pointer capture release errors
    }
  }
  activePointerId = null;
}

function handleKeydown(event: KeyboardEvent) {
  if (!isInteractive.value || !stackRef.value) return;
  const step = event.shiftKey ? 10 : 2;
  const rect = stackRef.value.getBoundingClientRect();

  if (event.key === 'ArrowLeft') {
    event.preventDefault();
    const clamped = clampGhostPosition(props.ghostX - step, props.ghostY, rect.width, rect.height);
    emit('update:ghostX', clamped.x);
  } else if (event.key === 'ArrowRight') {
    event.preventDefault();
    const clamped = clampGhostPosition(props.ghostX + step, props.ghostY, rect.width, rect.height);
    emit('update:ghostX', clamped.x);
  } else if (event.key === 'ArrowUp') {
    event.preventDefault();
    const clamped = clampGhostPosition(props.ghostX, props.ghostY - step, rect.width, rect.height);
    emit('update:ghostY', clamped.y);
  } else if (event.key === 'ArrowDown') {
    event.preventDefault();
    const clamped = clampGhostPosition(props.ghostX, props.ghostY + step, rect.width, rect.height);
    emit('update:ghostY', clamped.y);
  } else if (event.key === '+' || event.key === '=') {
    event.preventDefault();
    emit('update:ghostScale', clampGhostScale(props.ghostScale + 1));
  } else if (event.key === '-' || event.key === '_') {
    event.preventDefault();
    emit('update:ghostScale', clampGhostScale(props.ghostScale - 1));
  }
}
</script>

<template>
  <div id="preview" class="preview-wrap">
    <div
      id="stack"
      ref="stackRef"
      class="frame"
      :class="{ 'ghost-interactive': isInteractive, 'ghost-dragging': isDragging }"
      :tabindex="isInteractive ? 0 : undefined"
      :role="isInteractive ? 'group' : undefined"
      :aria-label="isInteractive ? 'Geser foto awal' : undefined"
      @pointerdown="handlePointerDown"
      @pointermove="handlePointerMove"
      @pointerup="handlePointerEnd"
      @pointercancel="handlePointerEnd"
      @keydown="handleKeydown"
    >
      <img id="img" :src="previewUrl" alt="Pratinjau foto luka yang dipilih" draggable="false" />
      <Transition name="ghost-fade">
        <img
          v-if="ghostActive && refImageUrl"
          id="ghost"
          :src="refImageUrl"
          alt=""
          aria-hidden="true"
          class="ghost-img"
          draggable="false"
          :style="ghostStyle"
        />
      </Transition>
    </div>

    <div class="fileinfo">
      <div class="file-meta">
        <span id="fname" class="fname">{{ fileName }}</span>
        <span id="fsize" class="fsize">{{ fileSizeText }}</span>
      </div>
      <div class="fileinfo-actions">
        <span class="fcheck">✓ Foto siap</span>
        <button
          id="replace"
          type="button"
          class="btn btn-sm"
          :disabled="disabled"
          @click="emit('replace')"
        >
          Ganti Foto
        </button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.preview-wrap {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.frame {
  position: relative;
  width: 100%;
  height: auto;
  max-height: 280px;
  border: 0;
  border-radius: 16px;
  overflow: hidden;
  background: rgba(232, 246, 243, 0.62);
  user-select: none;
}
.frame.ghost-interactive {
  cursor: grab;
  touch-action: none;
}
.frame.ghost-dragging {
  cursor: grabbing;
}
.frame.ghost-interactive:focus-visible {
  outline: 2px solid var(--navy);
  outline-offset: 2px;
}
.frame img {
  display: block;
  width: 100%;
  height: auto;
  max-height: 280px;
  object-fit: contain;
}
.frame img.ghost-img {
  position: absolute;
  inset: 0;
  height: 100%;
  max-height: none;
  pointer-events: none;
}
@media (min-width: 760px) {
  .frame {
    height: clamp(240px, 42vh, 380px);
    max-height: none;
  }
  .frame img {
    height: 100%;
    max-height: none;
  }
}
.fileinfo {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px 12px;
  flex-wrap: wrap;
}
.file-meta {
  display: flex;
  align-items: baseline;
  gap: 8px;
  min-width: 0;
  flex: 1;
}
.fname {
  font-size: 13px;
  color: var(--text-muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.fsize {
  font-size: 12.5px;
  color: var(--text-muted);
  flex: none;
}
.fileinfo-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex: none;
}
.fcheck {
  display: inline-flex;
  align-items: center;
  padding: 3px 10px;
  border-radius: 999px;
  background: rgba(15, 118, 110, 0.1);
  font-size: 12.5px;
  color: var(--ok);
  font-weight: 600;
}
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 44px;
  min-width: 44px;
  padding: 0 15px;
  font: inherit;
  font-size: 13px;
  font-weight: 600;
  border-radius: 999px;
  border: 0;
  background: rgba(15, 118, 110, 0.11);
  color: var(--navy);
  cursor: pointer;
  transition:
    background-color 180ms,
    color 180ms;
}
.btn:hover:not(:disabled) {
  background: var(--teal);
  color: #ffffff;
}
.btn:focus-visible {
  outline: 2px solid var(--navy);
  outline-offset: 2px;
}
.btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
.ghost-fade-enter-active {
  transition: opacity 200ms cubic-bezier(0.2, 0, 0, 1);
}
.ghost-fade-leave-active {
  transition: opacity 140ms cubic-bezier(0.4, 0, 1, 1);
}
.ghost-fade-enter-from,
.ghost-fade-leave-to {
  opacity: 0 !important;
}
@media (prefers-reduced-motion: reduce) {
  .ghost-fade-enter-active,
  .ghost-fade-leave-active {
    transition: none;
  }
}
</style>
