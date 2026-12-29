<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'

import { entryLabel, levelInfo, relationsFor, splitNames } from '@/data/options'
import { useBlacklistStore } from '@/stores/blacklist'
import type { Entry } from '@/types'

const props = defineProps<{ entry: Entry }>()
const emit = defineEmits<{ toggle: [entry: Entry] }>()

const router = useRouter()
const store = useBlacklistStore()

const level = computed(() => levelInfo(props.entry.level))
const reasons = computed(() => splitNames(props.entry.reasons))
const relations = computed(() => relationsFor(store.brandRelations, props.entry.brand))

/** 点击卡片任意位置（右侧按钮除外）直接进入编辑页 */
function openEdit() {
  void router.push(`/entry/${props.entry.id}/edit`)
}
</script>

<template>
  <article
    class="entry-card is-clickable"
    :class="{ 'is-unblocked': !entry.active }"
    role="link"
    tabindex="0"
    :aria-label="`编辑 ${entryLabel(entry)}`"
    @click="openEdit"
    @keydown.enter.self.prevent="openEdit"
    @keydown.space.self.prevent="openEdit"
  >
    <div class="entry-main">
      <div class="entry-top">
        <div class="entry-origin">
          <span v-if="!entry.active" class="unblocked-pill">已解封</span>
        </div>
        <span class="level-badge" :class="level.tone">{{ level.label }}</span>
      </div>

      <div class="entry-text">
        <span class="entry-title">{{ entryLabel(entry) }}</span>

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
          <span class="rating-star" :class="{ 'is-on': i <= entry.rating }" v-for="i in 5" :key="i" aria-hidden="true">★</span>
          <span class="rating-label">踩雷指数</span>
        </div>
      </div>

      <div class="entry-meta">
        <span v-if="entry.blocked_on">{{ entry.blocked_on }} 拉黑</span>
        <span v-if="!entry.active && entry.unblocked_on">{{ entry.unblocked_on }} 解封</span>
      </div>
    </div>

    <div class="entry-side">
      <button
        type="button"
        class="btn btn-sm entry-toggle"
        :class="entry.active ? 'btn-ghost' : 'btn-primary'"
        @click.stop="emit('toggle', entry)"
      >
        {{ entry.active ? '解除' : '重新拉黑' }}
      </button>
    </div>
  </article>
</template>
