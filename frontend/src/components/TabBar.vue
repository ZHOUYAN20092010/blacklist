<!-- 底部四栏导航：记录 / 字典 / 统计 / 设置 -->
<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

const route = useRoute()

const tabs = [
  { to: '/', label: '记录', icon: 'M12 3.5l8.5 4.2v5.1c0 4.6-3.4 7.6-8.5 9.2-5.1-1.6-8.5-4.6-8.5-9.2V7.7zM9 12l2 2 4-4' },
  { to: '/options', label: '字典', icon: 'M4 6h16M4 12h16M4 18h10M17 16v5M14.5 18.5h5' },
  { to: '/stats', label: '统计', icon: 'M5 19V11M10 19V5M15 19v-6M20 19V8' },
  { to: '/settings', label: '设置', icon: 'M4 7h16M4 12h16M4 17h16M9 5v4M15 10v4M7 15v4' },
]

const active = computed(() => (route.path.startsWith('/entry/') ? '/' : route.path))
</script>

<template>
  <nav class="tabbar glass" aria-label="主导航">
    <RouterLink
      v-for="tab in tabs"
      :key="tab.to"
      :to="tab.to"
      class="tab"
      :class="{ 'is-active': active === tab.to }"
      :aria-current="active === tab.to ? 'page' : undefined"
    >
      <svg viewBox="0 0 24 24" aria-hidden="true"><path :d="tab.icon" /></svg>
      <span>{{ tab.label }}</span>
    </RouterLink>
  </nav>
</template>
