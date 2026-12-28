/** 展示用的固定选项；品牌与拉黑原因以后端字典为准，可自由增改。 */
export const LEVELS = [
  { value: 1, label: '谨慎', short: '不推荐', tone: 'level-1' },
  { value: 2, label: '踩雷', short: '别买', tone: 'level-2' },
  { value: 3, label: '封杀', short: '永久拉黑', tone: 'level-3' },
] as const

export const OPTION_TABS = [
  { kind: 'brand', label: '品牌', placeholder: '例如：某奶制品' },
  { kind: 'reason', label: '拉黑原因', placeholder: '例如：喝完拉肚子' },
  { kind: 'category', label: '分类', placeholder: '例如：零食' },
  { kind: 'channel', label: '渠道', placeholder: '例如：社区团购' },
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
