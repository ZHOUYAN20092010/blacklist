export type OptionKind = 'brand' | 'reason' | 'category' | 'channel'

export interface OptionItem {
  id: number
  kind: OptionKind
  name: string
  note: string
  created_at: string
  count: number
}

export type OptionsMap = Record<OptionKind, OptionItem[]>

export interface Entry {
  id: number
  title: string
  brand: string
  category: string
  reasons: string
  detail: string
  level: number // 1 谨慎不推荐 / 2 踩雷别买 / 3 永久拉黑
  rating: number // 0-5 踩雷星级
  tags: string
  channel: string
  price: string
  blocked_on: string
  active: boolean
  unblocked_on: string
  unblock_note: string
  note: string
  image: string
  created_at: string
  updated_at: string
}

export type EntryInput = Partial<
  Omit<Entry, 'id' | 'active' | 'created_at' | 'updated_at' | 'reasons' | 'tags'>
> & {
  active?: boolean
  reasons?: string | string[]
  tags?: string | string[]
}

export interface Stats {
  total: number
  active: number
  unblocked: number
  brand_options: number
  reason_options: number
  by_level: Record<string, number>
  top_reasons: { name: string; count: number }[]
  top_brands: { name: string; count: number }[]
  by_month: { month: string; count: number }[]
}

export interface ExportData {
  app: string
  version: number
  exported_at: string
  entries: Entry[]
  options: Record<OptionKind, { name: string; note: string }[]>
}
