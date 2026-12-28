<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'

import { api } from '@/api/client'
import { levelInfo, relationsFor, splitNames } from '@/data/options'
import { useBlacklistStore } from '@/stores/blacklist'
import type { Entry } from '@/types'
import { assetUrl } from '@/utils/base'
import { askConfirm } from '@/utils/confirm'

const route = useRoute()
const router = useRouter()
const store = useBlacklistStore()
const entryId = Number(route.params.id)

const entry = ref<Entry | null>(null)
const error = ref('')
const busy = ref(false)

const level = computed(() => levelInfo(entry.value?.level ?? 2))
const reasons = computed(() => splitNames(entry.value?.reasons))
const photo = computed(() => assetUrl(entry.value?.image))
const relations = computed(() => relationsFor(store.brandRelations, entry.value?.brand ?? ''))

async function load() {
  try {
    entry.value = await api.get<Entry>(`/api/entries/${entryId}`)
  } catch (err) {
    error.value = err instanceof Error ? err.message : '加载失败'
  }
}

onMounted(async () => {
  await Promise.all([load(), store.fetchBrandRelations()])
})

async function toggleActive() {
  if (!entry.value) return
  if (entry.value.active) {
    const ok = await askConfirm(`确定解封「${entry.value.title || entry.value.brand}」吗？`, {
      title: '解封确认',
    })
    if (!ok) return
    await store.setActive(entryId, false)
  } else {
    await store.setActive(entryId, true)
  }
  await load()
}

async function remove() {
  if (!entry.value) return
  const ok = await askConfirm(`确定删除「${entry.value.title || entry.value.brand}」吗？此操作不可撤销。`, {
    title: '删除记录',
    danger: true,
    confirmText: '删除',
  })
  if (!ok) return
  busy.value = true
  try {
    await store.deleteEntry(entryId)
    await router.push('/')
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div class="detail-page">
    <div class="subhead">
      <RouterLink to="/" class="back-link">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 18l-6-6 6-6"/></svg>
        返回列表
      </RouterLink>
      <RouterLink v-if="entry" :to="`/entry/${entryId}/edit`" class="back-link">编辑</RouterLink>
    </div>

    <p v-if="error" class="card" style="color: var(--danger)">{{ error }}</p>
    <div v-else-if="!entry" class="empty">加载中…</div>

    <template v-else>
      <div class="card">
        <div class="detail-hero">
          <div style="flex: 1; min-width: 0">
            <div class="entry-origin">
              <span v-if="entry.brand" class="entry-brand">{{ entry.brand }}</span>
              <span v-if="!entry.active" class="unblocked-pill">已解封</span>
            </div>
            <h1 class="detail-title">{{ entry.title || entry.brand || '未命名记录' }}</h1>
            <div class="entry-origin">
              <span class="level-badge" :class="level.tone">{{ level.label }} · {{ level.short }}</span>
              <span v-if="entry.rating" class="rating-row" style="margin: 0">
                <span v-for="i in 5" :key="i" class="rating-star" :class="{ 'is-on': i <= entry.rating }">★</span>
                <span class="rating-label">踩雷指数</span>
              </span>
            </div>
            <div v-if="reasons.length" class="reason-list" style="margin-top: 12px">
              <span v-for="r in reasons" :key="r" class="reason-tag">{{ r }}</span>
            </div>
          </div>
          <div v-if="photo" class="detail-photo"><img :src="photo" :alt="entry.title" /></div>
        </div>
      </div>

      <div class="card detail-grid">
        <div class="detail-cell"><small>拉黑日期</small><strong>{{ entry.blocked_on || '未填' }}</strong></div>
        <div v-if="!entry.active" class="detail-cell"><small>解封日期</small><strong>{{ entry.unblocked_on || '未填' }}</strong></div>
        <div v-if="!entry.active && entry.unblock_note" class="detail-cell"><small>解封说明</small><strong>{{ entry.unblock_note }}</strong></div>
      </div>

      <div v-if="entry.event" class="card detail-block">
        <h3>拉黑事件</h3>
        <p>{{ entry.event }}</p>
      </div>

      <div v-if="relations.length" class="card detail-block">
        <h3>品牌关联</h3>
        <div class="relation-list">
          <div v-for="r in relations" :key="r.id" class="relation-row is-static">
            <RouterLink :to="{ path: '/', query: { brand: r.other } }" class="relation-brand">
              {{ r.other }}
            </RouterLink>
            <span v-if="r.note" class="relation-note-text">{{ r.note }}</span>
            <span v-else class="muted">未填备注</span>
          </div>
        </div>
      </div>

      <div v-if="entry.note" class="card detail-block">
        <h3>备注</h3>
        <p>{{ entry.note }}</p>
      </div>

      <div class="detail-actions">
        <button type="button" class="btn" :class="entry.active ? 'btn-ghost' : 'btn-primary'" @click="toggleActive">
          {{ entry.active ? '解封' : '重新拉黑' }}
        </button>
        <RouterLink :to="`/entry/${entryId}/edit`" class="btn btn-primary">编辑</RouterLink>
        <button type="button" class="btn btn-danger" :disabled="busy" @click="remove">删除</button>
      </div>
    </template>
  </div>
</template>
