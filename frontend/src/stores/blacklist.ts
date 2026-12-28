import { defineStore } from 'pinia'
import { ref } from 'vue'

import { api } from '@/api/client'
import type { BrandRelation, Entry, EntryInput, ExportData, OptionKind, OptionsMap, Stats } from '@/types'

export type ActiveFilter = 'all' | '1' | '0'
export type SortKey = 'recent' | 'oldest' | 'level' | 'brand'

function buildQuery(params: Record<string, string | number | null | undefined>): string {
  const sp = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (v !== '' && v !== null && v !== undefined) sp.set(k, String(v))
  }
  const s = sp.toString()
  return s ? `?${s}` : ''
}

export const useBlacklistStore = defineStore('blacklist', () => {
  const entries = ref<Entry[]>([])
  const options = ref<OptionsMap>({ brand: [], reason: [] })
  const brandRelations = ref<BrandRelation[]>([])
  const events = ref<{ name: string; count: number }[]>([])
  const stats = ref<Stats | null>(null)
  const loading = ref(false)
  const error = ref('')

  const q = ref('')
  const brand = ref('')
  const event = ref('')
  const reason = ref('')
  const active = ref<ActiveFilter>('all')
  const level = ref<number | null>(null)
  const sort = ref<SortKey>('recent')

  async function fetchEntries() {
    loading.value = true
    error.value = ''
    try {
      entries.value = await api.get<Entry[]>(
        '/api/entries' +
          buildQuery({
            q: q.value,
            brand: brand.value,
            event: event.value,
            reason: reason.value,
            active: active.value === 'all' ? '' : active.value,
            level: level.value,
            sort: sort.value,
          }),
      )
    } catch (err) {
      error.value = err instanceof Error ? err.message : '加载失败'
    } finally {
      loading.value = false
    }
  }

  async function fetchOptions() {
    options.value = await api.get<OptionsMap>('/api/options')
  }

  async function fetchBrandRelations() {
    try {
      brandRelations.value = await api.get<BrandRelation[]>('/api/brand-relations')
    } catch {
      /* 品牌关联加载失败不阻塞主流程 */
    }
  }

  async function fetchEvents() {
    try {
      events.value = await api.get<{ name: string; count: number }[]>('/api/events')
    } catch {
      /* 事件建议失败不阻塞主流程 */
    }
  }

  async function fetchStats() {
    try {
      stats.value = await api.get<Stats>('/api/stats')
    } catch {
      /* 统计失败不阻塞主流程 */
    }
  }

  /** 任何数据变更后同步刷新字典与统计，保证下拉和计数总是最新 */
  async function refreshMeta() {
    await Promise.all([fetchOptions(), fetchBrandRelations(), fetchEvents(), fetchStats()])
  }

  async function refreshAll() {
    await Promise.all([fetchEntries(), refreshMeta()])
  }

  function resetFilters() {
    q.value = ''
    brand.value = ''
    event.value = ''
    reason.value = ''
    active.value = 'all'
    level.value = null
    sort.value = 'recent'
  }

  const hasFilter = () =>
    Boolean(q.value || brand.value || event.value || reason.value || active.value !== 'all' || level.value)

  async function createEntry(data: EntryInput) {
    const item = await api.post<Entry>('/api/entries', data)
    await refreshAll()
    return item
  }

  async function updateEntry(id: number, data: EntryInput) {
    const item = await api.patch<Entry>(`/api/entries/${id}`, data)
    await refreshAll()
    return item
  }

  async function deleteEntry(id: number) {
    await api.del(`/api/entries/${id}`)
    await refreshAll()
  }

  async function setActive(id: number, isActive: boolean, note = '') {
    const item = await api.post<Entry>(`/api/entries/${id}/${isActive ? 'reblock' : 'unblock'}`, {
      note,
    })
    await refreshAll()
    return item
  }

  async function uploadCover(id: number, file: File) {
    const res = await api.uploadImage<{ image: string }>(`/api/entries/${id}/cover`, file)
    await refreshAll()
    return res.image
  }

  async function removeCover(id: number) {
    await api.del(`/api/entries/${id}/cover`)
    await refreshAll()
  }

  async function createOption(kind: OptionKind, name: string, note = '') {
    const item = await api.post<{ id: number }>(`/api/options/${kind}`, { name, note })
    await refreshMeta()
    return item
  }

  async function updateOption(kind: OptionKind, id: number, name: string, note = '') {
    const item = await api.patch<{ id: number }>(`/api/options/${kind}/${id}`, { name, note })
    await Promise.all([refreshMeta(), fetchEntries()])
    return item
  }

  async function deleteOption(kind: OptionKind, id: number) {
    await api.del(`/api/options/${kind}/${id}`)
    await refreshMeta()
  }

  async function createBrandRelation(brand: string, related: string, note = '') {
    const item = await api.post<BrandRelation>('/api/brand-relations', { brand, related, note })
    await Promise.all([fetchOptions(), fetchBrandRelations(), fetchStats()])
    return item
  }

  async function updateBrandRelation(id: number, note: string) {
    const item = await api.patch<BrandRelation>(`/api/brand-relations/${id}`, { note })
    await fetchBrandRelations()
    return item
  }

  async function deleteBrandRelation(id: number) {
    await api.del(`/api/brand-relations/${id}`)
    await Promise.all([fetchBrandRelations(), fetchStats()])
  }

  async function exportData() {
    return api.get<ExportData>('/api/export')
  }

  async function importData(data: unknown) {
    const res = await api.post<{
      entries: number
      options: number
      brand_relations?: number
    }>('/api/import', data)
    await refreshAll()
    return res
  }

  async function clearAll() {
    const res = await api.post<{ deleted: number }>('/api/clear')
    await refreshAll()
    return res
  }

  return {
    entries,
    options,
    brandRelations,
    events,
    stats,
    loading,
    error,
    q,
    brand,
    event,
    reason,
    active,
    level,
    sort,
    hasFilter,
    resetFilters,
    fetchEntries,
    fetchOptions,
    fetchBrandRelations,
    fetchEvents,
    fetchStats,
    refreshMeta,
    refreshAll,
    createEntry,
    updateEntry,
    deleteEntry,
    setActive,
    uploadCover,
    removeCover,
    createOption,
    updateOption,
    deleteOption,
    createBrandRelation,
    updateBrandRelation,
    deleteBrandRelation,
    exportData,
    importData,
    clearAll,
  }
})
