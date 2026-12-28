export type OptionKind = 'brand' | 'reason'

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
  event: string
  reasons: string
  level: number // 1 谨慎不推荐 / 2 踩雷别买 / 3 永久拉黑
  rating: number // 0-5 踩雷星级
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
  Omit<Entry, 'id' | 'active' | 'created_at' | 'updated_at' | 'reasons'>
> & {
  active?: boolean
  reasons?: string | string[]
}

export interface BrandRelation {
  id: number
  brand_a: string
  brand_b: string
  note: string
  created_at: string
  updated_at: string
}

export interface Stats {
  total: number
  active: number
  unblocked: number
  brand_options: number
  reason_options: number
  brand_relations: number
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
  brand_relations: { brand_a: string; brand_b: string; note: string }[]
}
