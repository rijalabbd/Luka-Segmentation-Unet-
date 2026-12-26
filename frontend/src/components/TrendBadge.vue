<script setup lang="ts">
import type { TrendBadgeTone } from '@/lib/trenLabels'

interface Props {
  tone: TrendBadgeTone
  label: string
}

defineProps<Props>()
</script>

<template>
  <span class="badge" :class="tone">
    <svg
      v-if="tone === 'good'"
      viewBox="0 0 16 16"
      fill="none"
      stroke="currentColor"
      stroke-width="1.5"
      stroke-linecap="round"
      stroke-linejoin="round"
      aria-hidden="true"
    >
      <path d="M8 3v10M4 9l4 4 4-4" />
    </svg>
    <svg
      v-else-if="tone === 'warn'"
      viewBox="0 0 16 16"
      fill="none"
      stroke="currentColor"
      stroke-width="1.5"
      stroke-linecap="round"
      stroke-linejoin="round"
      aria-hidden="true"
    >
      <path d="M8 13V3M4 7l4-4 4 4" />
    </svg>
    <svg
      v-else-if="tone === 'neutral'"
      viewBox="0 0 16 16"
      fill="none"
      stroke="currentColor"
      stroke-width="1.5"
      stroke-linecap="round"
      stroke-linejoin="round"
      aria-hidden="true"
    >
      <path d="M3 8h10M9 4l4 4-4 4" />
    </svg>
    <svg
      v-else
      viewBox="0 0 16 16"
      fill="none"
      stroke="currentColor"
      stroke-width="1.5"
      aria-hidden="true"
    >
      <circle cx="8" cy="8" r="3.5" />
    </svg>
    <span class="badge-text">{{ label }}</span>
  </span>
</template>

<style scoped>
.badge {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12.5px;
  font-weight: 600;
  line-height: 1.35;
  max-width: 100%;
  min-width: 0;
  white-space: normal;
  overflow-wrap: anywhere;
}
.badge svg {
  width: 13px;
  height: 13px;
  flex: none;
}
.badge-text {
  min-width: 0;
}
.badge.good {
  background: var(--green-soft, #edf5ef);
  color: var(--green, #2b5e3f);
}
.badge.warn {
  background: var(--amber-soft, #fbf2e3);
  color: var(--amber, #8a4a12);
}
.badge.neutral {
  background: var(--band, #f2ece2);
  color: var(--text-2, #4e4942);
}
.badge.new {
  background: var(--band, #f2ece2);
  color: var(--text-muted, #6e685f);
}
@media (max-width: 760px) {
  .badge {
    padding: 3px 9px;
    font-size: 12px;
  }
}
</style>
