import type { BrandRelation } from '@/types'

/** 展示用的固定选项；品牌与拉黑原因以后端字典为准，可自由增改。 */
export const LEVELS = [
  { value: 1, label: '谨慎', short: '不推荐', tone: 'level-1' },
  { value: 2, label: '踩雷', short: '别买', tone: 'level-2' },
  { value: 3, label: '封杀', short: '永久拉黑', tone: 'level-3' },
] as const

export const OPTION_TABS = [
  { kind: 'brand', label: '品牌', placeholder: '例如：某奶制品' },
  { kind: 'reason', label: '拉黑原因', placeholder: '例如：喝完拉肚子' },
] as const

export function levelInfo(level: number) {
  return LEVELS.find((l) => l.value === level) ?? LEVELS[1]
}

export function splitNames(raw: string | null | undefined): string[] {
  return (raw || '')
    .replace(/，/g, ',')
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean)
}

/** 无向品牌关联里，找出某个品牌对应的另一端。 */
export function relationOther(rel: BrandRelation, brand: string): string {
  return rel.brand_a === brand ? rel.brand_b : rel.brand_a
}

/** 筛选出与某个品牌相关的全部关联（带 other 字段方便展示）。 */
export function relationsFor(
  relations: BrandRelation[],
  brand: string,
): (BrandRelation & { other: string })[] {
  const target = brand.trim()
  if (!target) return []
  return relations
    .filter((r) => r.brand_a === target || r.brand_b === target)
    .map((r) => ({ ...r, other: relationOther(r, target) }))
}
