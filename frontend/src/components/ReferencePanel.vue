<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';

const props = defineProps<{
  activeRefTab: 'baseline' | 'latest';
  hasDistinctLatest: boolean;
  activeDateLabel: string;
  latestShortDate: string;
  activeImageUrl: string | null;
  activeOverlayUrl: string | null;
  showContour: boolean;
  comparisonSentence?: string;
  missingPhotoSentence?: string;
}>();

const emit = defineEmits<{
  (e: 'update:activeRefTab', value: 'baseline' | 'latest'): void;
  (e: 'update:showContour', value: boolean): void;
}>();

const isZoomOpen = ref(false);
const openBtnRef = ref<HTMLButtonElement | null>(null);
const closeBtnRef = ref<HTMLButtonElement | null>(null);

watch(isZoomOpen, (open) => {
  nextTick(() => {
    if (open) closeBtnRef.value?.focus();
    else openBtnRef.value?.focus();
  });
});

const refTitle = computed(() => {
  const prefix = props.activeRefTab === 'latest' && props.hasDistinctLatest ? 'Foto terakhir' : 'Foto awal';
  return props.activeDateLabel ? `${prefix} ${props.activeDateLabel}` : prefix;
});

const displayedImageUrl = computed(() => {
  if (props.showContour && props.activeOverlayUrl) {
    return props.activeOverlayUrl;
  }
  return props.activeImageUrl;
});

function toggleRefSource() {
  emit('update:activeRefTab', props.activeRefTab === 'latest' ? 'baseline' : 'latest');
}

function handleContourChange(event: Event) {
  const checked = (event.target as HTMLInputElement).checked;
  emit('update:showContour', checked);
}

function handleKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape' && isZoomOpen.value) {
    isZoomOpen.value = false;
  }
}

onMounted(() => {
  window.addEventListener('keydown', handleKeydown);
});

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleKeydown);
});
</script>

<template>
  <section id="ref" class="ref-panel" aria-label="Foto pembanding">
    <template v-if="activeImageUrl">
      <div class="ref-stage">
        <div class="ref-head">
          <div class="ref-compact-body">
            <span class="ref-kicker" aria-hidden="true">
              <span class="ref-kicker-dot"></span>
              Acuan Visual
            </span>
            <p class="ref-caption">{{ refTitle }}</p>
            <button
              v-if="hasDistinctLatest"
              type="button"
              class="ref-switch"
              @click="toggleRefSource"
            >
              {{ activeRefTab === 'latest' ? 'Lihat foto awal' : `Lihat foto terakhir (${latestShortDate})` }}
            </button>
          </div>

          <button
            id="ref-open"
            ref="openBtnRef"
            type="button"
            class="btn ref-open-btn"
            :aria-label="`Perbesar ${refTitle}`"
            @click="isZoomOpen = true"
          >
            Perbesar
          </button>
        </div>

        <div class="ref-frame" @click="isZoomOpen = true">
          <span class="ref-corner tl" aria-hidden="true"></span>
          <span class="ref-corner tr" aria-hidden="true"></span>
          <span class="ref-corner bl" aria-hidden="true"></span>
          <span class="ref-corner br" aria-hidden="true"></span>
          <Transition name="ref-swap" mode="out-in">
            <img
              id="ref-img"
              :key="displayedImageUrl || activeImageUrl || activeRefTab"
              class="ref-thumb-sm"
              :src="displayedImageUrl || activeImageUrl"
              :alt="refTitle"
              decoding="async"
            />
          </Transition>
        </div>
      </div>

      <p v-if="missingPhotoSentence" class="ref-missing ref-missing-sub">{{ missingPhotoSentence }}</p>
    </template>

    <template v-else>
      <div class="ref-empty-stage">
        <div class="ref-empty-icon" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
            <rect x="3.5" y="5" width="17" height="14" rx="2.5" />
            <circle cx="9" cy="10" r="1.6" />
            <path d="m20.5 15.2-4.4-4.2L7 19" />
          </svg>
        </div>

        <p class="ref-missing">
          {{
            comparisonSentence ||
            'Belum ada foto pembanding dari kunjungan sebelumnya. Ikuti panduan foto di bawah.'
          }}
        </p>
        <p v-if="missingPhotoSentence" class="ref-missing ref-missing-sub">
          {{ missingPhotoSentence }}
        </p>
        <button
          v-if="hasDistinctLatest"
          type="button"
          class="ref-switch"
          @click="toggleRefSource"
        >
          {{ activeRefTab === 'latest' ? 'Lihat foto awal' : `Lihat foto terakhir (${latestShortDate})` }}
        </button>
      </div>
    </template>

    <Teleport to="body">
      <Transition name="ref-modal">
        <div
          v-if="isZoomOpen && displayedImageUrl"
          id="zoom"
          class="modal-back"
          role="dialog"
          aria-modal="true"
          :aria-label="refTitle"
          @click.self="isZoomOpen = false"
        >
          <div class="modal wide">
            <div class="cap">
              <h2>{{ refTitle }}</h2>
              <button id="z-close" ref="closeBtnRef" type="button" class="btn" @click="isZoomOpen = false">Tutup</button>
            </div>
            <img :src="displayedImageUrl" :alt="refTitle" decoding="async" />
            <label v-if="activeOverlayUrl" class="contour-toggle">
              <input
                id="toggle-ref-contour"
                type="checkbox"
                :checked="showContour"
                @change="handleContourChange"
              />
              <span>Tampilkan garis tepi luka</span>
            </label>
          </div>
        </div>
      </Transition>
    </Teleport>
  </section>
</template>

<style scoped>
.ref-panel {
  display: flex;
  flex-direction: column;
  gap: 8px;
  height: 100%;
}
.ref-stage {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 14px;
  border: 0;
  border-radius: 18px;
  background: #faf7f2;
}
.ref-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}
.ref-kicker {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  font-weight: 600;
  color: var(--teal);
}
.ref-kicker-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--teal);
}
.ref-frame {
  position: relative;
  width: 100%;
  height: clamp(180px, 33vh, 305px);
  border-radius: 14px;
  background: #ffffff;
  display: grid;
  place-items: center;
  overflow: hidden;
  cursor: zoom-in;
}
.ref-corner {
  position: absolute;
  width: 14px;
  height: 14px;
  border-color: rgba(46, 94, 84, 0.32);
  border-style: solid;
  border-width: 0;
  pointer-events: none;
  z-index: 2;
}
.ref-corner.tl {
  top: 8px;
  left: 8px;
  border-top-width: 2px;
  border-left-width: 2px;
  border-top-left-radius: 5px;
}
.ref-corner.tr {
  top: 8px;
  right: 8px;
  border-top-width: 2px;
  border-right-width: 2px;
  border-top-right-radius: 5px;
}
.ref-corner.bl {
  bottom: 8px;
  left: 8px;
  border-bottom-width: 2px;
  border-left-width: 2px;
  border-bottom-left-radius: 5px;
}
.ref-corner.br {
  bottom: 8px;
  right: 8px;
  border-bottom-width: 2px;
  border-right-width: 2px;
  border-bottom-right-radius: 5px;
}
.ref-thumb-sm {
  width: 100%;
  height: 100%;
  object-fit: contain;
  border-radius: 10px;
  border: 0;
  background: transparent;
  display: block;
  cursor: zoom-in;
}
.ref-empty-stage {
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 10px;
  min-height: 215px;
  padding: 20px 18px;
  border: 0;
  border-radius: 18px;
  background: #faf7f2;
}
.ref-empty-icon {
  width: 44px;
  height: 44px;
  border-radius: 13px;
  background: #ffffff;
  color: var(--teal);
  display: grid;
  place-items: center;
}
.ref-empty-icon svg {
  width: 22px;
  height: 22px;
}
.ref-compact-body {
  flex: 1 1 auto;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.ref-caption {
  margin: 0;
  font-size: 14px;
  font-weight: 600;
  color: var(--navy);
  line-height: 1.3;
}
.ref-open-btn {
  flex: none;
  padding: 0 14px;
}
@media (max-width: 759px) {
  .ref-stage {
    flex-direction: row;
    align-items: center;
    gap: 10px;
    padding: 12px;
  }
  .ref-head {
    order: 2;
    flex: 1;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 10px;
    min-width: 0;
  }
  .ref-compact-body {
    flex: 1 1 135px;
    min-width: 0;
  }
  .ref-open-btn {
    min-height: 36px;
    padding: 0 12px;
    font-size: 12.5px;
  }
  .ref-switch {
    padding: 0;
    margin: 2px 0 0;
    min-height: 32px;
    font-size: 12.5px;
  }
  .ref-frame {
    order: 1;
    width: 60px;
    height: 60px;
    flex: none;
    border-radius: 12px;
  }
  .ref-corner {
    display: none;
  }
  .ref-thumb-sm {
    object-fit: cover;
  }
  .ref-empty-stage {
    min-height: 0;
    padding: 14px;
  }
  .ref-empty-mograph {
    width: 128px;
    height: 68px;
  }
}
.contour-toggle {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-height: 44px;
  margin-top: 8px;
  font-size: 13.5px;
  font-weight: 500;
  color: var(--navy);
  cursor: pointer;
}
.contour-toggle input {
  width: 18px;
  height: 18px;
  accent-color: var(--teal);
  cursor: pointer;
}
.ref-switch {
  align-self: flex-start;
  display: inline-flex;
  align-items: center;
  justify-content: flex-start;
  text-align: left;
  line-height: 1.35;
  min-height: 44px;
  background: none;
  border: 0;
  padding: 0 4px;
  margin: -6px 0;
  font: inherit;
  font-size: 13px;
  font-weight: 600;
  color: var(--teal);
  cursor: pointer;
  text-decoration: underline;
  text-underline-offset: 2px;
}
.ref-switch:hover {
  color: var(--navy);
}
.ref-switch:focus-visible {
  outline: 2px solid var(--navy);
  outline-offset: 2px;
  border-radius: 3px;
}
.ref-missing {
  margin: 0;
  font-size: 13.5px;
  line-height: 1.5;
  color: var(--text-2);
}
.ref-missing-sub {
  margin-top: 2px;
  color: var(--text-muted);
}
.modal-back {
  --navy: #243b35;
  --teal: #2e5e54;
  --border: #e5ddd0;
  --border-strong: #cec3b2;
  --surface: #ffffff;
  --bg: #faf7f2;
  --radius: 12px;
  --sans: 'Poppins', Inter, system-ui, sans-serif;
  position: fixed;
  inset: 0;
  background: rgba(35, 33, 30, 0.4);
  -webkit-backdrop-filter: blur(8px);
  backdrop-filter: blur(8px);
  display: grid;
  place-items: center;
  padding: 16px;
  z-index: 1000;
  font-family: var(--sans);
}
.modal.wide {
  background: #ffffff;
  -webkit-backdrop-filter: blur(18px) saturate(1.4);
  backdrop-filter: blur(18px) saturate(1.4);
  border: 1px solid var(--border);
  border-radius: 20px;
  max-width: 760px;
  width: 100%;
  padding: 20px;
  box-shadow: 0 24px 56px -14px rgba(35, 33, 30, 0.2);
}
.modal.wide img {
  display: block;
  width: 100%;
  max-height: 70vh;
  object-fit: contain;
  border-radius: 12px;
  border: 1px solid var(--border);
}
.modal.wide .cap {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
}
.modal.wide .cap h2 {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  color: var(--navy);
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
  background: #ebf2ee;
  color: var(--teal);
  cursor: pointer;
  transition:
    background-color 180ms,
    color 180ms;
}
.btn:hover {
  background: var(--teal);
  color: #ffffff;
}
.btn:focus-visible {
  outline: 2px solid var(--navy);
  outline-offset: 2px;
}

.ref-swap-enter-active {
  transition:
    opacity 180ms cubic-bezier(0.2, 0, 0, 1),
    transform 180ms cubic-bezier(0.2, 0, 0, 1);
}
.ref-swap-leave-active {
  transition:
    opacity 120ms cubic-bezier(0.4, 0, 1, 1),
    transform 120ms cubic-bezier(0.4, 0, 1, 1);
}
.ref-swap-enter-from {
  opacity: 0;
  transform: scale(0.96);
}
.ref-swap-leave-to {
  opacity: 0;
  transform: scale(0.98);
}

.ref-modal-enter-active {
  transition: opacity 220ms cubic-bezier(0.2, 0, 0, 1);
}
.ref-modal-leave-active {
  transition: opacity 150ms cubic-bezier(0.4, 0, 1, 1);
}
.ref-modal-enter-from,
.ref-modal-leave-to {
  opacity: 0;
}
.ref-modal-enter-active .modal.wide {
  transition:
    transform 240ms cubic-bezier(0.2, 0, 0, 1),
    opacity 220ms cubic-bezier(0.2, 0, 0, 1);
}
.ref-modal-leave-active .modal.wide {
  transition:
    transform 150ms cubic-bezier(0.4, 0, 1, 1),
    opacity 150ms cubic-bezier(0.4, 0, 1, 1);
}
.ref-modal-enter-from .modal.wide {
  transform: scale(0.95) translateY(8px);
  opacity: 0;
}
.ref-modal-leave-to .modal.wide {
  transform: scale(0.97);
  opacity: 0;
}

@media (prefers-reduced-motion: reduce) {
  .ref-swap-enter-active,
  .ref-swap-leave-active,
  .ref-modal-enter-active,
  .ref-modal-leave-active,
  .ref-modal-enter-active .modal.wide,
  .ref-modal-leave-active .modal.wide {
    transition: none;
  }
}
</style>
