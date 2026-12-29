<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { storeToRefs } from 'pinia'

import EntryCard from '@/components/EntryCard.vue'
import { LEVELS, entryLabel } from '@/data/options'
import { useBlacklistStore } from '@/stores/blacklist'
import type { Entry } from '@/types'
import { askConfirm } from '@/utils/confirm'

const store = useBlacklistStore()
const route = useRoute()
const { entries, options, events, stats, loading, error, q, brand, event, reason, active, level, sort } =
  storeToRefs(store)

let searchTimer: ReturnType<typeof setTimeout> | undefined
const toast = ref('')

function showToast(msg: string) {
  toast.value = msg
  setTimeout(() => (toast.value = ''), 2200)
}

onMounted(() => {
  // 从详情页点「品牌关联」跳过来时，自动按该品牌筛选
  const queryBrand = route.query.brand
  if (typeof queryBrand === 'string' && queryBrand.trim()) store.brand = queryBrand.trim()
  void store.refreshAll()
})

// 筛选条件变化就重新请求；搜索输入做 250ms 防抖
watch([brand, event, reason, active, level, sort], () => void store.fetchEntries())
watch(q, () => {
  if (searchTimer) clearTimeout(searchTimer)
  searchTimer = setTimeout(() => void store.fetchEntries(), 250)
})

async function toggleEntry(entry: Entry) {
  if (entry.active) {
    const ok = await askConfirm(`确定解封「${entryLabel(entry)}」吗？记录会保留在「已解封」里。`, {
      title: '解封确认',
    })
    if (!ok) return
    await store.setActive(entry.id, false)
    showToast('已解封')
  } else {
    await store.setActive(entry.id, true)
    showToast('已重新拉黑')
  }
}
</script>

<template>
  <div class="page">
    <section class="hero">
      <p class="page-kicker">BULIST</p>
      <h1 class="hero-title">BuList</h1>
      <p class="hero-sub">踩过的坑记下来，下次别再买重样。</p>
    </section>

    <div class="stat-strip">
      <div class="stat-pill">
        <strong>{{ stats ? stats.active : '—' }}</strong>
        <span>拉黑中</span>
      </div>
      <div class="stat-pill">
        <strong>{{ stats ? stats.unblocked : '—' }}</strong>
        <span>已解封</span>
      </div>
      <div class="stat-pill">
        <strong>{{ options.brand.length }}</strong>
        <span>自定义品牌</span>
      </div>
      <div class="stat-pill">
        <strong>{{ options.reason.length }}</strong>
        <span>拉黑原因</span>
      </div>
    </div>

    <section class="card filters">
      <div class="search-box">
        <svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>
        <input v-model="q" class="input" type="search" placeholder="搜索" aria-label="搜索拉黑记录" />
      </div>

      <div class="filter-row">
        <div class="seg" role="group" aria-label="拉黑状态">
          <button type="button" :class="{ 'is-active': active === 'all' }" :aria-pressed="active === 'all'" @click="active = 'all'">全部</button>
          <button type="button" :class="{ 'is-active': active === '1' }" :aria-pressed="active === '1'" @click="active = '1'">拉黑中</button>
          <button type="button" :class="{ 'is-active': active === '0' }" :aria-pressed="active === '0'" @click="active = '0'">已解封</button>
        </div>
        <select v-model="brand" class="select" aria-label="按品牌筛选">
          <option value="">全部品牌</option>
          <option v-for="o in options.brand" :key="o.id" :value="o.name">{{ o.name }} ({{ o.count }})</option>
        </select>
        <select v-model="reason" class="select" aria-label="按原因筛选">
          <option value="">全部原因</option>
          <option v-for="o in options.reason" :key="o.id" :value="o.name">{{ o.name }} ({{ o.count }})</option>
        </select>
        <select v-model="event" class="select" aria-label="按事件筛选">
          <option value="">全部事件</option>
          <option v-for="e in events" :key="e.name" :value="e.name">{{ e.name }} ({{ e.count }})</option>
        </select>
        <select v-model.number="level" class="select" aria-label="按等级筛选">
          <option :value="null">全部等级</option>
          <option v-for="l in LEVELS" :key="l.value" :value="l.value">{{ l.label }} · {{ l.short }}</option>
        </select>
        <select v-model="sort" class="select" aria-label="排序">
          <option value="recent">最近更新</option>
          <option value="oldest">最早拉黑</option>
          <option value="level">等级从高到低</option>
          <option value="brand">按品牌</option>
        </select>
        <button v-if="store.hasFilter()" type="button" class="btn btn-sm btn-ghost" @click="store.resetFilters()">
          清空筛选
        </button>
      </div>
    </section>

    <p v-if="error" class="card" style="color: var(--danger)">{{ error }}</p>

    <div v-if="loading && !entries.length" class="empty">加载中…</div>
    <div v-else-if="!entries.length" class="empty">
      <strong>{{ store.hasFilter() ? '没有符合条件的记录' : '还没有拉黑记录' }}</strong>
      <span>{{ store.hasFilter() ? '换个筛选条件试试' : '点右下角 + 记下第一个踩雷吧' }}</span>
      <RouterLink v-if="!store.hasFilter()" to="/entry/new" class="btn btn-primary">记一条拉黑</RouterLink>
    </div>

    <div v-else class="entry-list">
      <EntryCard v-for="entry in entries" :key="entry.id" :entry="entry" @toggle="toggleEntry" />
    </div>

    <Transition name="mask">
      <div v-if="toast" class="toast glass" role="status" aria-live="polite">{{ toast }}</div>
    </Transition>
  </div>
</template>
