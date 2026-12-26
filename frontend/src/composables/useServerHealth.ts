import { readonly, ref } from 'vue'
import { checkServerHealth } from '@/api/patients'
import type { HealthResponse } from '@/types/patient'

const serverOnline = ref<boolean | null>(null)
const healthLabel = ref('Memeriksa server...')
const healthInfo = ref<HealthResponse | null>(null)
const isChecking = ref(false)

let inflightPromise: Promise<void> | null = null

export async function ensureServerHealth(force = false): Promise<void> {
  if (!force && serverOnline.value !== null) {
    return
  }
  if (inflightPromise && !force) {
    return inflightPromise
  }

  isChecking.value = true
  if (serverOnline.value === null) {
    healthLabel.value = 'Memeriksa server...'
  }

  const req = checkServerHealth()
    .then((h) => {
      healthInfo.value = h
      serverOnline.value = h.status === 'ok'
      healthLabel.value = h.status === 'ok' ? 'Server terhubung' : 'Server tidak terhubung'
    })
    .catch(() => {
      healthInfo.value = null
      serverOnline.value = false
      healthLabel.value = 'Server tidak terhubung'
    })
    .finally(() => {
      isChecking.value = false
      inflightPromise = null
    })

  inflightPromise = req
  return req
}

export function resetServerHealthForTest(): void {
  serverOnline.value = null
  healthLabel.value = 'Memeriksa server...'
  healthInfo.value = null
  isChecking.value = false
  inflightPromise = null
}

export function useServerHealth() {
  return {
    serverOnline: readonly(serverOnline),
    healthLabel: readonly(healthLabel),
    healthInfo: readonly(healthInfo),
    isChecking: readonly(isChecking),
    ensureServerHealth,
  }
}
