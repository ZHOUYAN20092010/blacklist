<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'

import { entryLabel, levelInfo, relationsFor } from '@/data/options'
import { useBlacklistStore } from '@/stores/blacklist'
import type { Entry } from '@/types'

const props = defineProps<{ entry: Entry }>()
const emit = defineEmits<{ toggle: [entry: Entry] }>()

const router = useRouter()
const store = useBlacklistStore()

const level = computed(() => levelInfo(props.entry.level))
const relations = computed(() => relationsFor(store.brandRelations, props.entry.brand))

/** 第 i 颗星的填充比例：1 满星 / 0.5 半星 / 0 空 */
function starFill(i: number): number {
  const r = Number(props.entry.rating) || 0
  if (r >= i) return 1
  if (r >= i - 0.5) return 0.5
  return 0
}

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
      <div class="entry-heading">
        <span class="entry-title">{{ entryLabel(entry) }}</span>
        <span v-if="!entry.active" class="unblocked-pill">已解封</span>
      </div>

      <div class="entry-traits">
        <span class="level-badge" :class="level.tone">{{ level.label }}</span>
        <span v-if="entry.rating > 0" class="rating-row" :aria-label="`踩雷指数 ${entry.rating} 星`">
          <span v-for="i in 5" :key="i" class="rating-star" aria-hidden="true">
            <span class="star-stack">
              <span class="star-empty">★</span>
              <span class="star-filled" :style="{ width: starFill(i) * 100 + '%' }">★</span>
            </span>
          </span>
          <span class="rating-label">踩雷指数</span>
        </span>
      </div>

      <!-- 关联与日期合并为一行：没有关联时不占额外空行，卡片更紧凑且高度一致 -->
      <div class="entry-footer">
        <div v-if="relations.length" class="entry-relations">
          <span v-for="r in relations" :key="r.id" class="relation-chip" :title="r.note">
            关联 {{ r.other }}<template v-if="r.note"> · {{ r.note }}</template>
          </span>
        </div>
        <div class="entry-meta">
          <span v-if="entry.blocked_on">{{ entry.blocked_on }} 拉黑</span>
          <span v-if="!entry.active && entry.unblocked_on">{{ entry.unblocked_on }} 解封</span>
        </div>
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
