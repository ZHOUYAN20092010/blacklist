<!--
  左侧栏：≥1100px 常驻，<1100px 抽屉。
  三段：浏览入口 / 状态筛选 / 品牌与原因筛选（均来自后端字典，随增删改实时刷新）。
-->
<script setup lang="ts">
import { computed } from 'vue'
import { storeToRefs } from 'pinia'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { useBlacklistStore, type ActiveFilter } from '@/stores/blacklist'

defineProps<{ open: boolean }>()
const emit = defineEmits<{ close: [] }>()

const route = useRoute()
const router = useRouter()
const store = useBlacklistStore()
const { active, brand, reason, stats, options } = storeToRefs(store)

const navs = [
  { to: '/', label: '拉黑记录', icon: 'M12 3.5l8.5 4.2v5.1c0 4.6-3.4 7.6-8.5 9.2-5.1-1.6-8.5-4.6-8.5-9.2V7.7zM9 12l2 2 4-4' },
  { to: '/options', label: '自定义字典', icon: 'M4 6h16M4 12h16M4 18h10M17 16v5M14.5 18.5h5' },
  { to: '/stats', label: '统计', icon: 'M5 19V11M10 19V5M15 19v-6M20 19V8' },
  { to: '/settings', label: '数据设置', icon: 'M4 7h16M4 12h16M4 17h16M9 5v4M15 10v4M7 15v4' },
]

const activeNav = computed(() => {
  const path = route.path
  if (path.startsWith('/entry/')) return '/'
  return path
})

const statuses: { key: ActiveFilter; label: string; count: number | string }[] = [
  { key: 'all', label: '全部', count: stats.value?.total ?? '—' },
  { key: '1', label: '拉黑中', count: stats.value?.active ?? '—' },
  { key: '0', label: '已解封', count: stats.value?.unblocked ?? '—' },
]

const usedReasons = computed(() =>
  options.value.reason.filter((o) => o.count > 0).slice(0, 10),
)

async function pickStatus(key: ActiveFilter) {
  active.value = key
  if (route.path !== '/') await router.push('/')
  emit('close')
}

async function pickBrand(name: string) {
  brand.value = brand.value === name ? '' : name
  if (route.path !== '/') await router.push('/')
  emit('close')
}

async function pickReason(name: string) {
  reason.value = reason.value === name ? '' : name
  if (route.path !== '/') await router.push('/')
  emit('close')
}
</script>

<template>
  <aside class="app-side" :class="{ 'is-open': open }" aria-label="侧栏导航">
    <div class="side-head">
      <RouterLink to="/" class="side-brand">
        避雷本
        <small>记踩雷 · 不重蹈</small>
      </RouterLink>
      <button class="side-close" type="button" aria-label="收起侧栏" @click="emit('close')">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" /></svg>
      </button>
    </div>

    <div class="side-scroll">
      <p class="side-section">浏览</p>
      <nav class="side-nav">
        <RouterLink
          v-for="item in navs"
          :key="item.to"
          :to="item.to"
          class="side-item"
          :class="{ 'is-active': activeNav === item.to }"
        >
          <svg class="side-ico" viewBox="0 0 24 24" aria-hidden="true"><path :d="item.icon" /></svg>
          <span class="side-name">{{ item.label }}</span>
        </RouterLink>
      </nav>

      <p class="side-section">状态</p>
      <nav class="side-nav">
        <button
          v-for="item in statuses"
          :key="item.key"
          type="button"
          class="side-item"
          :class="{ 'is-active': active === item.key }"
          :aria-pressed="active === item.key"
          @click="pickStatus(item.key)"
        >
          <span class="side-name">{{ item.label }}</span>
          <span class="side-count">{{ item.count }}</span>
        </button>
      </nav>

      <p class="side-section">品牌</p>
      <nav class="side-nav">
        <button
          type="button"
          class="side-item"
          :class="{ 'is-active': !brand }"
          @click="pickBrand('')"
        >
          <span class="side-name">全部品牌</span>
        </button>
        <button
          v-for="item in options.brand"
          :key="item.id"
          type="button"
          class="side-item"
          :class="{ 'is-active': brand === item.name }"
          @click="pickBrand(item.name)"
        >
          <span class="side-name">{{ item.name }}</span>
          <span class="side-count">{{ item.count }}</span>
        </button>
        <p v-if="!options.brand.length" class="side-empty">还没有品牌，去「自定义字典」加一个。</p>
      </nav>

      <template v-if="usedReasons.length">
        <p class="side-section">高频原因</p>
        <nav class="side-nav">
          <button
            v-for="item in usedReasons"
            :key="item.id"
            type="button"
            class="side-item"
            :class="{ 'is-active': reason === item.name }"
            @click="pickReason(item.name)"
          >
            <span class="side-name">{{ item.name }}</span>
            <span class="side-count">{{ item.count }}</span>
          </button>
        </nav>
      </template>
    </div>

    <div class="side-bottom">
      <RouterLink to="/entry/new" class="side-new-btn" @click="emit('close')">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14" /></svg>
        记一条拉黑
      </RouterLink>
      <p class="side-tip">品牌、拉黑原因都能在「自定义字典」里随时增删改名。</p>
    </div>
  </aside>
</template>
