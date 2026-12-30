<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { storeToRefs } from 'pinia'

import { LEVELS } from '@/data/options'
import { useBlacklistStore } from '@/stores/blacklist'

const store = useBlacklistStore()
const { stats, reasons } = storeToRefs(store)
const error = ref('')

onMounted(async () => {
  try {
    await Promise.all([store.fetchStats(), store.fetchReasons()])
  } catch (err) {
    error.value = err instanceof Error ? err.message : '加载统计失败'
  }
})

const maxMonth = computed(() => Math.max(1, ...(stats.value?.by_month.map((r) => r.count) ?? [1])))
const maxLevel = computed(() =>
  Math.max(1, ...LEVELS.map((l) => stats.value?.by_level[String(l.value)] ?? 0)),
)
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
      <p class="page-kicker">STATS</p>
      <h1 class="hero-title">避雷统计</h1>
      <p class="hero-sub">拉黑等级与新增趋势。</p>
    </section>

    <p v-if="error" class="card" style="color: var(--danger)">{{ error }}</p>

    <template v-if="stats">
      <div class="stat-grid">
        <div class="stat-card"><strong>{{ stats.total }}</strong><span>全部记录</span></div>
        <div class="stat-card"><strong>{{ stats.active }}</strong><span>拉黑中</span></div>
        <div class="stat-card"><strong>{{ stats.unblocked }}</strong><span>已解封</span></div>
        <div class="stat-card"><strong>{{ stats.brand_options }}</strong><span>自定义品牌</span></div>
        <div class="stat-card"><strong>{{ stats.brand_relations }}</strong><span>品牌关联</span></div>
        <div class="stat-card"><strong>{{ reasons.length }}</strong><span>拉黑原因</span></div>
      </div>

      <section class="card">
        <h3 style="margin-bottom: 12px">拉黑等级分布</h3>
        <div class="bar-list">
          <div v-for="l in LEVELS" :key="l.value" class="bar-row" :class="`is-level-${l.value}`">
            <div class="bar-head"><span>{{ l.label }} · {{ l.short }}</span><span>{{ stats.by_level[String(l.value)] ?? 0 }}</span></div>
            <div class="bar-track">
              <div class="bar-fill" :style="{ width: `${((stats.by_level[String(l.value)] ?? 0) / maxLevel) * 100}%` }"></div>
            </div>
          </div>
        </div>
      </section>

      <section class="card">
        <h3 style="margin-bottom: 12px">近 6 个月新增</h3>
        <div class="month-chart">
          <div v-for="m in stats.by_month" :key="m.month" class="month-col">
            <span class="muted" style="font-size: 0.7rem">{{ m.count || '' }}</span>
            <div class="month-bar" :style="{ height: `${(m.count / maxMonth) * 95}%` }"></div>
            <span class="month-label">{{ m.month.slice(5) }}月</span>
          </div>
        </div>
      </section>
    </template>
  </div>
</template>
