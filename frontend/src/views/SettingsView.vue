<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'

import { useBlacklistStore } from '@/stores/blacklist'
import { askConfirm } from '@/utils/confirm'

const store = useBlacklistStore()
const error = ref('')
const toast = ref('')
const busy = ref(false)

onMounted(() => void store.refreshMeta())

function showToast(msg: string) {
  toast.value = msg
  setTimeout(() => (toast.value = ''), 2600)
}

async function exportJson() {
  error.value = ''
  try {
    const data = await store.exportData()
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `blacklist-${new Date().toISOString().slice(0, 10)}.json`
    a.click()
    URL.revokeObjectURL(url)
    showToast(`已导出 ${data.entries.length} 条记录`)
  } catch (err) {
    error.value = err instanceof Error ? err.message : '导出失败'
  }
}

async function importJson(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  error.value = ''
  busy.value = true
  try {
    const parsed = JSON.parse(await file.text()) as unknown
    const res = await store.importData(parsed)
    const relationPart = res.brand_relations ? `、${res.brand_relations} 组品牌关联` : ''
    showToast(`导入完成：新增 ${res.entries} 条记录、${res.options} 个字典项${relationPart}`)
  } catch (err) {
    error.value = err instanceof Error ? err.message : '导入失败，请确认文件格式正确'
  } finally {
    busy.value = false
  }
}

async function clearAll() {
  const ok = await askConfirm(
    '将删除全部拉黑记录与上传图片（自定义字典保留）。此操作不可撤销，建议先导出备份。',
    { title: '清空全部记录', danger: true, confirmText: '确认清空' },
  )
  if (!ok) return
  error.value = ''
  const res = await store.clearAll()
  showToast(`已清空 ${res.deleted} 条记录`)
}
</script>

<template>
  <div class="page">
    <div class="subhead">
      <RouterLink to="/" class="back-link">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 18l-6-6 6-6"/></svg>
        返回记录
      </RouterLink>
    </div>

    <section class="hero">
      <p class="page-kicker">DATA & SETTINGS</p>
      <h1 class="hero-title">数据设置</h1>
      <p class="hero-sub">数据存在本机 SQLite 里，导出一份 JSON 就能随时备份或迁移。</p>
    </section>

    <p v-if="error" class="card" style="color: var(--danger)">{{ error }}</p>

    <section class="card setting-card">
      <h3>备份与迁移</h3>
      <p class="muted">导出包含全部拉黑记录、自定义字典与品牌关联；导入时同名同日期的记录默认跳过，不会重复。</p>
      <div class="setting-actions">
        <button type="button" class="btn btn-primary" @click="exportJson">导出 JSON</button>
        <label class="btn btn-ghost" :class="{ 'is-disabled': busy }">
          {{ busy ? '导入中…' : '导入 JSON' }}
          <input type="file" accept="application/json,.json" style="display: none" @change="importJson" />
        </label>
      </div>
    </section>

    <section class="card setting-card">
      <h3>清空记录</h3>
      <p class="muted">删除所有记录与图片，保留品牌 / 拉黑原因字典与品牌关联。</p>
      <div class="setting-actions">
        <button type="button" class="btn btn-danger" @click="clearAll">清空全部记录</button>
      </div>
    </section>

    <section class="card setting-card">
      <h3>关于避雷本</h3>
      <p class="muted">
        记录踩雷商品与品牌，自定义拉黑原因与等级，支持解封、重新拉黑、图片与统计。<br />
        Home Assistant 加载项模式下数据位于 /data/blacklist.db；直连模式位于 backend/data/blacklist.db。
      </p>
    </section>

    <Transition name="mask">
      <div v-if="toast" class="toast">{{ toast }}</div>
    </Transition>
  </div>
</template>
