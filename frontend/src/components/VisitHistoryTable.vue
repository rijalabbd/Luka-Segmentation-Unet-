<script setup lang="ts">
import { computed, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import { resolveStorageUrl } from '@/api/patients'
import TrendBadge from '@/components/TrendBadge.vue'
import { TREN_LABELS, getVisitTrendBadge } from '@/lib/trenLabels'
import type { VisitRecord } from '@/types/patient'
import { formatDateID } from '@/utils/formatters'
import {
  filterH5DisplayWarnings,
  formatVisitChangePhrase,
  formatVisitDisplayArea,
  getLatestVisitForDeletion,
  getVisitsNewestFirst,
} from '@/utils/h5Summary'
import { type WarningMeta } from '@/utils/visitWarnings'

interface Props {
  visits: VisitRecord[]
  allowDelete?: boolean
}

const props = withDefaults(defineProps<Props>(), {
  allowDelete: false,
})

const emit = defineEmits<{
  requestDelete: [visit: VisitRecord]
}>()

const router = useRouter()
const failedThumbs = ref<Set<number>>(new Set())

const displayVisits = computed(() => getVisitsNewestFirst(props.visits))
const latestVisitId = computed(() => getLatestVisitForDeletion(props.visits)?.id ?? null)

function visitNumber(v: VisitRecord): number {
  if (v.visit_index !== null && v.visit_index !== undefined) return v.visit_index
  const posFromEnd = displayVisits.value.indexOf(v)
  return posFromEnd >= 0 ? displayVisits.value.length - posFromEnd : 1
}

function isLatestVisit(v: VisitRecord): boolean {
  return latestVisitId.value !== null && v.id === latestVisitId.value
}

function areaText(v: VisitRecord): string {
  return formatVisitDisplayArea(v)
}

function badgeForVisit(v: VisitRecord) {
  return getVisitTrendBadge(v.trend_status, visitNumber(v))
}

function mobileBadgeLabel(v: VisitRecord): string {
  const num = visitNumber(v)
  const phrase = formatVisitChangePhrase(v, num)
  if (phrase !== '—') return phrase
  return badgeForVisit(v).label
}

function activeRowWarnings(v: VisitRecord): WarningMeta[] {
  return filterH5DisplayWarnings(v.warnings, v.pac_basis, v.pac)
}

function warningSummaryLabel(list: WarningMeta[]): string {
  return `Peringatan: ${list.map((w) => w.title).join('; ')}`
}

function thumbUrl(v: VisitRecord): string {
  if (!v.image_path || failedThumbs.value.has(v.id)) return ''
  return resolveStorageUrl(v.image_path)
}

function onThumbError(visitId: number) {
  const next = new Set(failedThumbs.value)
  next.add(visitId)
  failedThumbs.value = next
}

function handleRowSpaceKey(e: KeyboardEvent, visitId: number) {
  if (e.key !== ' ' && e.code !== 'Space') return
  e.preventDefault()
  void router.push(`/kunjungan/${visitId}`)
}
</script>

<template>
  <section class="card section" aria-labelledby="t-table">
    <div class="sec-head">
      <h2 id="t-table">Daftar Kunjungan</h2>
    </div>

    <div v-if="displayVisits.length === 0" class="empty-table" role="status">
      Belum ada kunjungan tersimpan.
    </div>

    <template v-else>
      <ol class="visit-list-mobile">
        <li v-for="v in displayVisits" :key="`m-${v.id}`" class="v-card">
          <div class="v-main">
            <div class="thumb-box thumb-box-mobile">
              <img
                v-if="thumbUrl(v)"
                class="visit-thumb"
                :src="thumbUrl(v)"
                :alt="`Foto luka kunjungan ${visitNumber(v)}`"
                width="56"
                height="56"
                loading="lazy"
                decoding="async"
                @error="onThumbError(v.id)"
              />
              <span v-else class="thumb-placeholder" aria-hidden="true">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6">
                  <rect x="3" y="5" width="18" height="14" rx="2" />
                  <circle cx="8.5" cy="10" r="1.5" />
                  <path d="m21 15-4.5-4.5L7 19" />
                </svg>
              </span>
            </div>

            <div class="v-body">
              <div class="v-title-row">
                <RouterLink
                  class="v-link"
                  :to="`/kunjungan/${v.id}`"
                  @keydown="handleRowSpaceKey($event, v.id)"
                >
                  Kunjungan {{ visitNumber(v) }} · {{ formatDateID(v.visit_date) }}
                  <span v-if="activeRowWarnings(v).length > 0" class="sr">
                    ({{ warningSummaryLabel(activeRowWarnings(v)) }})
                  </span>
                </RouterLink>
                <span
                  v-if="activeRowWarnings(v).length > 0"
                  class="warn-icon warn-icon-title"
                  :title="warningSummaryLabel(activeRowWarnings(v))"
                  :aria-label="warningSummaryLabel(activeRowWarnings(v))"
                  role="img"
                >
                  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                    <path d="M12 3 2.5 20h19L12 3Z" />
                    <path d="M12 10v4M12 17h.01" />
                  </svg>
                </span>
              </div>

              <div class="v-meta-row">
                <span class="v-area">{{ areaText(v) }}</span>

                <span v-if="visitNumber(v) === 1" class="v-first-txt">
                  {{ TREN_LABELS.baseline }}
                </span>
                <TrendBadge
                  v-else
                  :tone="badgeForVisit(v).tone"
                  :label="mobileBadgeLabel(v)"
                />
              </div>
            </div>

            <span class="v-chev" aria-hidden="true">›</span>
          </div>

          <div v-if="allowDelete && isLatestVisit(v)" class="v-foot-action">
            <button
              class="btn-del-inline"
              type="button"
              :aria-label="`Hapus Kunjungan ${visitNumber(v)}`"
              @click="emit('requestDelete', v)"
            >
              Hapus kunjungan terakhir
            </button>
          </div>
        </li>
      </ol>

      <div class="visit-table-desktop">
        <table role="table">
          <thead>
            <tr role="row">
              <th role="columnheader" scope="col">Kunjungan</th>
              <th role="columnheader" scope="col">Tanggal</th>
              <th role="columnheader" scope="col">Luas luka</th>
              <th role="columnheader" scope="col">Perubahan</th>
              <th role="columnheader" scope="col">Status</th>
              <th role="columnheader" scope="col">Aksi</th>
            </tr>
          </thead>
          <tbody id="visitRows" role="rowgroup">
            <tr v-for="v in displayVisits" :key="`d-${v.id}`" role="row">
              <td role="cell">
                <div class="d-visit-cell">
                  <div class="thumb-box thumb-box-desktop">
                    <img
                      v-if="thumbUrl(v)"
                      class="visit-thumb"
                      :src="thumbUrl(v)"
                      :alt="`Foto luka kunjungan ${visitNumber(v)}`"
                      width="48"
                      height="48"
                      loading="lazy"
                      decoding="async"
                      @error="onThumbError(v.id)"
                    />
                    <span v-else class="thumb-placeholder" aria-hidden="true">
                      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6">
                        <rect x="3" y="5" width="18" height="14" rx="2" />
                        <circle cx="8.5" cy="10" r="1.5" />
                        <path d="m21 15-4.5-4.5L7 19" />
                      </svg>
                    </span>
                  </div>
                  <span class="visit-num">Kunjungan {{ visitNumber(v) }}</span>
                </div>
              </td>

              <td role="cell">{{ formatDateID(v.visit_date) }}</td>

              <td role="cell" class="num">{{ areaText(v) }}</td>

              <td role="cell">{{ formatVisitChangePhrase(v, visitNumber(v)) }}</td>

              <td role="cell">
                <div class="status-cell">
                  <TrendBadge
                    :tone="badgeForVisit(v).tone"
                    :label="badgeForVisit(v).label"
                  />
                  <span
                    v-if="activeRowWarnings(v).length > 0"
                    class="warn-icon"
                    :title="warningSummaryLabel(activeRowWarnings(v))"
                    :aria-label="warningSummaryLabel(activeRowWarnings(v))"
                    role="img"
                  >
                    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true">
                      <path d="M12 3 2.5 20h19L12 3Z" />
                      <path d="M12 10v4M12 17h.01" />
                    </svg>
                  </span>
                </div>
              </td>

              <td role="cell">
                <div class="acts">
                  <RouterLink
                    class="btn btn-secondary"
                    :to="`/kunjungan/${v.id}`"
                    :aria-label="`Lihat hasil Kunjungan ${visitNumber(v)}`"
                  >
                    Lihat Hasil
                  </RouterLink>

                  <button
                    v-if="allowDelete && isLatestVisit(v)"
                    class="btn btn-danger-outline"
                    type="button"
                    :aria-label="`Hapus Kunjungan ${visitNumber(v)}`"
                    @click="emit('requestDelete', v)"
                  >
                    Hapus
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <p class="tbl-foot">Hanya kunjungan terakhir yang bisa dihapus.</p>
    </template>
  </section>
</template>

<style scoped>
.card {
  background: rgba(255, 255, 255, 0.8);
  -webkit-backdrop-filter: blur(16px) saturate(1.4);
  backdrop-filter: blur(16px) saturate(1.4);
  border: 1px solid rgba(255, 255, 255, 0.94);
  border-radius: 22px;
  box-shadow:
    0 18px 42px -18px rgba(11, 46, 51, 0.14),
    inset 0 1px 0 rgba(255, 255, 255, 0.96);
  overflow: hidden;
}
.section {
  margin-top: 16px;
}
.sec-head {
  padding: 18px 22px 0;
}
.sec-head h2 {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  color: var(--navy);
}
.empty-table {
  padding: 16px 20px 20px;
  font-size: 14px;
  color: var(--text-2);
}

.visit-list-mobile {
  display: none;
  list-style: none;
  margin: 12px 0 0;
  padding: 0;
  border-top: 1px solid var(--border);
}
.v-card {
  border-bottom: 1px solid var(--border);
}
.v-card:last-child {
  border-bottom: 0;
}
.v-main {
  position: relative;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  min-height: 82px;
  min-width: 0;
  cursor: pointer;
}
.v-main:has(.v-link:focus-visible) {
  outline: 2px solid var(--teal);
  outline-offset: -2px;
}
.v-body {
  min-width: 0;
  flex: 1;
}
.sr {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
}
.v-title-row {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}
.warn-icon-title {
  flex-shrink: 0;
  pointer-events: none;
}
.v-link {
  font-size: 14.5px;
  font-weight: 650;
  color: var(--navy);
  text-decoration: none;
  overflow-wrap: anywhere;
}
.v-link:focus-visible {
  outline: none;
}
.v-link::after {
  content: '';
  position: absolute;
  inset: 0;
  z-index: 1;
}
.v-meta-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 8px;
  margin-top: 4px;
  min-width: 0;
}
.v-area {
  font-family: var(--mono);
  font-variant-numeric: tabular-nums;
  font-size: 13.5px;
  font-weight: 700;
  color: var(--navy);
}
.v-first-txt {
  font-size: 12.5px;
  color: var(--muted);
  font-weight: 500;
}
.v-chev {
  flex: none;
  font-size: 20px;
  line-height: 1;
  color: var(--muted);
}
.v-foot-action {
  padding: 0 16px 8px 84px;
  display: flex;
  justify-content: flex-start;
}
.btn-del-inline {
  position: relative;
  z-index: 2;
  display: inline-flex;
  align-items: center;
  min-height: 44px;
  min-width: 44px;
  padding: 0 8px;
  margin-left: -8px;
  border: 0;
  background: transparent;
  font: inherit;
  font-size: 13px;
  font-weight: 600;
  color: var(--error);
  cursor: pointer;
  border-radius: 6px;
}
.btn-del-inline:hover {
  background: var(--error-soft);
}

.thumb-box {
  flex: none;
  border-radius: 10px;
  overflow: hidden;
  background: rgba(226, 241, 238, 0.72);
  border: 0;
  display: grid;
  place-items: center;
}
.thumb-box-mobile {
  width: 56px;
  height: 56px;
}
.thumb-box-desktop {
  width: 48px;
  height: 48px;
}
.visit-thumb {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.thumb-placeholder {
  display: grid;
  place-items: center;
  width: 100%;
  height: 100%;
  color: var(--muted);
}
.thumb-placeholder svg {
  width: 22px;
  height: 22px;
}

.warn-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--amber);
  flex: none;
}
.warn-icon svg {
  width: 16px;
  height: 16px;
}

.visit-table-desktop {
  margin-top: 12px;
  border-top: 1px solid var(--border);
  overflow-x: auto;
}
table {
  width: 100%;
  border-collapse: collapse;
}
th {
  font-size: 12px;
  font-weight: 600;
  text-align: left;
  color: var(--text-2);
  padding: 10px 14px;
  background: rgba(230, 246, 242, 0.55);
  border-bottom: 1px solid var(--border);
  white-space: nowrap;
}
td {
  padding: 12px 14px;
  border-bottom: 1px solid var(--border);
  vertical-align: middle;
  font-size: 14px;
  color: var(--text);
}
tbody tr {
  transition: background-color 160ms;
}
tbody tr:hover td {
  background: rgba(230, 246, 242, 0.36);
}
tr:last-child td {
  border-bottom: 0;
}
.d-visit-cell {
  display: flex;
  align-items: center;
  gap: 10px;
}
.visit-num {
  font-weight: 650;
  color: var(--text);
  white-space: nowrap;
}
.num {
  font-family: var(--mono);
  font-variant-numeric: tabular-nums;
  font-weight: 700;
  color: var(--navy);
  white-space: nowrap;
}
.status-cell {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}
.acts {
  display: flex;
  align-items: center;
  gap: 8px;
}
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 44px;
  min-width: 44px;
  padding: 0 16px;
  font: inherit;
  font-size: 13px;
  font-weight: 600;
  border-radius: 999px;
  border: 0;
  cursor: pointer;
  text-decoration: none;
  white-space: nowrap;
  transition:
    background-color 180ms,
    color 180ms;
}
.btn-secondary {
  background: rgba(15, 118, 110, 0.1);
  color: var(--teal);
}
.btn-secondary:hover {
  background: var(--teal);
  color: #ffffff;
}
.btn-danger-outline {
  background: rgba(220, 38, 38, 0.09);
  color: var(--error);
}
.btn-danger-outline:hover {
  background: var(--error);
  color: #ffffff;
}
.tbl-foot {
  margin: 0;
  padding: 10px 20px;
  font-size: 12px;
  color: var(--muted);
  border-top: 1px solid var(--border);
}

@media (max-width: 760px) {
  .sec-head {
    padding: 14px 16px 0;
  }
  .visit-list-mobile {
    display: block;
  }
  .visit-table-desktop {
    display: none;
  }
  .tbl-foot {
    padding: 10px 16px;
  }
}
@media (pointer: coarse) {
  .btn,
  .btn-del-inline {
    min-height: 44px;
    min-width: 44px;
  }
}
</style>
