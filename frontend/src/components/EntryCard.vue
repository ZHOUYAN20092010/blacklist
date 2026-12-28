<script setup lang="ts">
import { computed } from 'vue'
import { RouterLink } from 'vue-router'

import { levelInfo, relationsFor, splitNames } from '@/data/options'
import { useBlacklistStore } from '@/stores/blacklist'
import type { Entry } from '@/types'
import { assetUrl } from '@/utils/base'

const props = defineProps<{ entry: Entry }>()
const emit = defineEmits<{ toggle: [entry: Entry] }>()
const store = useBlacklistStore()

const level = computed(() => levelInfo(props.entry.level))
const reasons = computed(() => splitNames(props.entry.reasons))
const photo = computed(() => assetUrl(props.entry.image))
const relations = computed(() => relationsFor(store.brandRelations, props.entry.brand))
</script>

<template>
  <article class="entry-card" :class="{ 'is-unblocked': !entry.active }">
    <div class="entry-top">
      <div class="entry-origin">
        <span v-if="entry.brand" class="entry-brand">{{ entry.brand }}</span>
        <span v-if="!entry.active" class="unblocked-pill">已解封</span>
      </div>
      <span class="level-badge" :class="level.tone">{{ level.label }}</span>
    </div>

    <div class="entry-body">
      <div class="entry-text">
        <RouterLink :to="`/entry/${entry.id}`" class="entry-title">
          {{ entry.title || entry.brand || '未命名记录' }}
        </RouterLink>

        <div v-if="reasons.length" class="reason-list">
          <span v-for="r in reasons" :key="r" class="reason-tag">{{ r }}</span>
        </div>

        <p v-if="entry.event" class="entry-event">{{ entry.event }}</p>

        <div v-if="relations.length" class="entry-relations">
          <span v-for="r in relations" :key="r.id" class="relation-chip" :title="r.note">
            关联 {{ r.other }}<template v-if="r.note"> · {{ r.note }}</template>
          </span>
        </div>

        <div v-if="entry.rating > 0" class="rating-row" :aria-label="`踩雷指数 ${entry.rating} 星`">
          <span class="rating-star" :class="{ 'is-on': i <= entry.rating }" v-for="i in 5" :key="i">★</span>
          <span class="rating-label">踩雷指数</span>
        </div>
      </div>

      <RouterLink v-if="photo" :to="`/entry/${entry.id}`" class="entry-photo">
        <img :src="photo" :alt="entry.title" />
      </RouterLink>
    </div>

    <div class="entry-meta">
      <span v-if="entry.blocked_on">{{ entry.blocked_on }} 拉黑</span>
      <span v-if="!entry.active && entry.unblocked_on">{{ entry.unblocked_on }} 解封</span>
    </div>

    <div class="entry-actions">
      <button type="button" class="btn btn-sm btn-ghost" @click="emit('toggle', entry)">
        {{ entry.active ? '解封' : '重新拉黑' }}
      </button>
      <RouterLink :to="`/entry/${entry.id}`" class="btn btn-sm btn-ghost">详情</RouterLink>
      <RouterLink :to="`/entry/${entry.id}/edit`" class="btn btn-sm btn-ghost">编辑</RouterLink>
    </div>
  </article>
</template>
