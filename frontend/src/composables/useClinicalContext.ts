import { readonly, ref } from 'vue'

export interface ActiveClinicalContext {
  patientId: string
  patientName: string | null
  visitIndex?: number | null
  visitStatus?: 'draft' | 'final' | null
  location?: string | null
}

const clinicalContext = ref<ActiveClinicalContext | null>(null)

export function setClinicalContext(ctx: ActiveClinicalContext): void {
  clinicalContext.value = { ...ctx }
}

export function clearClinicalContext(): void {
  clinicalContext.value = null
}

export function useClinicalContext() {
  return {
    clinicalContext: readonly(clinicalContext),
    setClinicalContext,
    clearClinicalContext,
  }
}
