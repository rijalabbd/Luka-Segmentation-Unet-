<script setup lang="ts">
defineProps<{
  openByDefault: boolean;
}>();
</script>

<template>
  <details id="guide" class="guide-card" :open="openByDefault">
    <summary class="guide-summary">
      <span>Panduan foto</span>
      <span class="guide-chevron" aria-hidden="true">▾</span>
    </summary>
    <div class="guide-body">
      <ol class="guide-list">
        <li>
          <span class="guide-num" aria-hidden="true">01</span>
          <div class="guide-step-copy">
            <strong>Jarak sama</strong>
            <span>Ambil dari jarak yang sama dengan foto sebelumnya.</span>
          </div>
        </li>
        <li>
          <span class="guide-num" aria-hidden="true">02</span>
          <div class="guide-step-copy">
            <strong>Kamera tegak lurus</strong>
            <span>Arahkan lensa sejajar dengan permukaan luka, tidak miring.</span>
          </div>
        </li>
        <li>
          <span class="guide-num" aria-hidden="true">03</span>
          <div class="guide-step-copy">
            <strong>Cahaya cukup</strong>
            <span>Pastikan luka terlihat jelas, tanpa bayangan gelap.</span>
          </div>
        </li>
        <li>
          <span class="guide-num" aria-hidden="true">04</span>
          <div class="guide-step-copy">
            <strong>Tanpa filter</strong>
            <span>Gunakan kamera biasa tanpa efek atau pemotongan.</span>
          </div>
        </li>
        <li>
          <span class="guide-num" aria-hidden="true">05</span>
          <div class="guide-step-copy">
            <strong>Sertakan penggaris</strong>
            <span>Letakkan penggaris di dekat luka bila ingin mengukur dalam cm².</span>
          </div>
        </li>
      </ol>
    </div>
  </details>
</template>

<style scoped>
.guide-card {
  margin-top: 20px;
  background: rgba(255, 255, 255, 0.78);
  -webkit-backdrop-filter: blur(14px) saturate(1.35);
  backdrop-filter: blur(14px) saturate(1.35);
  border: 1px solid rgba(255, 255, 255, 0.92);
  border-radius: 18px;
  box-shadow:
    0 12px 30px -16px rgba(11, 46, 51, 0.12),
    inset 0 1px 0 rgba(255, 255, 255, 0.94);
  overflow: hidden;
}
.guide-summary {
  list-style: none;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 14px 20px;
  min-height: 44px;
  font-size: 14px;
  font-weight: 600;
  color: var(--navy);
  cursor: pointer;
  user-select: none;
}
.guide-summary::-webkit-details-marker {
  display: none;
}
.guide-summary:hover {
  background: rgba(230, 246, 242, 0.55);
}
.guide-summary:focus-visible {
  outline: 2px solid var(--navy);
  outline-offset: -2px;
}
.guide-chevron {
  font-size: 14px;
  color: var(--text-muted);
  transition: transform var(--dur);
}
.guide-card[open] .guide-chevron {
  transform: rotate(180deg);
}
.guide-num {
  display: inline-grid;
  place-items: center;
  width: 26px;
  height: 26px;
  border-radius: 8px;
  background: rgba(15, 118, 110, 0.09);
  color: var(--teal);
  font-family: var(--mono, ui-monospace, monospace);
  font-size: 12px;
  font-weight: 700;
  flex: none;
  margin-top: 1px;
}
.guide-body {
  padding: 0 20px 18px;
  border-top: 1px solid rgba(172, 203, 198, 0.42);
}
.guide-list {
  list-style: none;
  margin: 14px 0 0;
  padding: 0;
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
  gap: 12px 18px;
  font-size: 13px;
  line-height: 1.45;
  color: var(--text-2);
}
.guide-list li {
  display: flex;
  align-items: flex-start;
  gap: 10px;
}
.guide-step-ic {
  width: 32px;
  height: 32px;
  flex: none;
  margin-top: 1px;
}
.guide-step-ic svg {
  width: 32px;
  height: 32px;
  display: block;
}
.guide-step-copy {
  min-width: 0;
}
.guide-list li strong {
  display: block;
  color: var(--navy);
  font-size: 13.5px;
  font-weight: 600;
}
@media (prefers-reduced-motion: reduce) {
  .guide-chevron {
    transition: none;
  }
}
@media (max-width: 640px) {
  .guide-summary {
    padding: 12px 16px;
  }
  .guide-body {
    padding: 0 16px 16px;
  }
}
</style>
