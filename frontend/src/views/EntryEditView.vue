<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { storeToRefs } from 'pinia'

import { api } from '@/api/client'
import SegmentedControl from '@/components/SegmentedControl.vue'
import { LEVELS, brandKey, relationOther, relationsFor, splitNames } from '@/data/options'
import { useBlacklistStore } from '@/stores/blacklist'
import type { BrandRelation, Entry, EntryInput } from '@/types'
import { useChipInput } from '@/utils/chipInput'
import { askConfirm } from '@/utils/confirm'

const route = useRoute()
const router = useRouter()
const store = useBlacklistStore()
const { options, brandRelations } = storeToRefs(store)

const isEdit = computed(() => route.name === 'entry-edit')
const entryId = computed(() => (isEdit.value ? Number(route.params.id) : 0))

const title = ref('')
const brand = ref('')
const event = ref('')
const blockedOn = ref(new Date().toISOString().slice(0, 10))
const level = ref(2)
const levelOptions = LEVELS.map((l) => ({ value: String(l.value), label: `${l.label} · ${l.short}` }))
const levelModel = computed({
  get: () => String(level.value),
  set: (v: string) => (level.value = Number(v)),
})
const rating = ref(0)
const note = ref('')
const selectedReasons = ref<string[]>([])
const saving = ref(false)
const error = ref('')

/** 品牌：输入框内直接输入新品牌，点右侧箭头展开已有品牌列表选择；合并为一个控件 */
const brandCombo = ref<HTMLElement | null>(null)
const brandMenuOpen = ref(false)
// 只有用户正在输入时才按输入内容过滤；点箭头展开时始终列出全部已有品牌（方便编辑时切换）
const brandQuery = ref('')
const brandMenuOptions = computed(() => {
  const q = brandKey(brandQuery.value)
  if (!q) return options.value.brand
  return options.value.brand.filter((o) => brandKey(o.name).includes(q))
})

function toggleBrandMenu() {
  brandQuery.value = ''
  brandMenuOpen.value = !brandMenuOpen.value
}

function onBrandInput() {
  brandQuery.value = brand.value
  brandMenuOpen.value = true
}

function pickBrand(name: string) {
  brand.value = name
  brandQuery.value = ''
  brandMenuOpen.value = false
}

function onDocPointerDown(ev: PointerEvent) {
  if (!brandMenuOpen.value) return
  const combo = brandCombo.value
  if (combo && !combo.contains(ev.target as Node)) brandMenuOpen.value = false
}

onBeforeUnmount(() => document.removeEventListener('pointerdown', onDocPointerDown))

/** 第 i 颗星的填充比例：1 满星 / 0.5 半星 / 0 空 */
function starFill(i: number): number {
  if (rating.value >= i) return 1
  if (rating.value >= i - 0.5) return 0.5
  return 0
}

/** 单击星星：点当前满星 → 半星，再点同一位置半星 → 清零，其它情况 → 该星满星 */
function onStarClick(i: number, ev: MouseEvent) {
  if (ev.detail > 1) {
    // 双击的第二下直接落到半星，避免先闪一下清零
    rating.value = i - 0.5
    return
  }
  if (rating.value === i) rating.value = i - 0.5
  else if (rating.value === i - 0.5) rating.value = 0
  else rating.value = i
}

/** 双击星星 → 该星半星（例如已选 4 星，双击/再点第 4 颗 → 3.5 星） */
function setHalfStar(i: number) {
  rating.value = i - 0.5
}

// 事件：只展示本条记录自己的事件（新建时不沿用历史，编辑时也不混入库里其他记录的事件）。
const eventChoices = computed(() => {
  const current = event.value.trim()
  return current ? [{ name: current, count: 0 }] : []
})

function pickEvent(name: string) {
  event.value = event.value === name ? '' : name
}

// 拉黑原因：不做字典，随每条记录自由添加（可多选）；只展示本条记录自己的原因。
const reasonChoices = computed(() =>
  selectedReasons.value.map((name) => ({ name, count: 0 })),
)

function toggleReason(name: string) {
  const idx = selectedReasons.value.indexOf(name)
  if (idx >= 0) selectedReasons.value.splice(idx, 1)
  else selectedReasons.value.push(name)
}

// 行内新建输入框（事件 / 拉黑原因共用同一套防空回填逻辑，见 utils/chipInput.ts）
const {
  open: addingEvent,
  value: newEvent,
  openKey: eventOpenKey,
  setEl: setEventInputEl,
  start: startNewEvent,
  cancel: closeNewEvent,
  confirm: confirmNewEvent,
  markTyping: markEventTyping,
  onInput: onNewEventInput,
  onKeydown: onEventKeydown,
} = useChipInput({
  onConfirm: (name) => {
    event.value = name
  },
})

const {
  open: addingReason,
  value: newReason,
  openKey: reasonOpenKey,
  setEl: setReasonInputEl,
  start: startNewReason,
  cancel: closeNewReason,
  confirm: confirmNewReason,
  markTyping: markReasonTyping,
  onInput: onNewReasonInput,
  onKeydown: onReasonKeydown,
} = useChipInput({
  onConfirm: (name) => {
    if (!selectedReasons.value.includes(name)) selectedReasons.value.push(name)
  },
})

/** 保存成功后把表单恢复到初始状态，保证下一条从空白开始 */
function resetForm() {
  title.value = ''
  brand.value = ''
  event.value = ''
  closeNewEvent()
  closeNewReason()
  blockedOn.value = new Date().toISOString().slice(0, 10)
  level.value = 2
  rating.value = 0
  note.value = ''
  selectedReasons.value = []
  relationBrand.value = ''
  relationNote.value = ''
  relationError.value = ''
}

// 品牌关联（可选属性）
const relationBrand = ref('')
const relationNote = ref('')
const relationError = ref('')
const currentBrand = computed(() => brand.value.trim())
const currentRelations = computed(() => relationsFor(brandRelations.value, currentBrand.value))
const relatedBrandOptions = computed(() => {
  const linked = new Set(currentRelations.value.map((r) => r.other))
  return options.value.brand.filter((o) => o.name !== currentBrand.value && !linked.has(o.name))
})

onMounted(async () => {
  document.addEventListener('pointerdown', onDocPointerDown)
  await Promise.all([store.fetchOptions(), store.fetchBrandRelations()])
  if (!isEdit.value) return
  try {
    const item = await api.get<Entry>(`/api/entries/${entryId.value}`)
    title.value = item.title === '所有' ? '' : item.title
    brand.value = item.brand
    event.value = item.event
    blockedOn.value = item.blocked_on
    level.value = item.level || 2
    rating.value = item.rating || 0
    note.value = item.note
    selectedReasons.value = splitNames(item.reasons)
  } catch (err) {
    error.value = err instanceof Error ? err.message : '加载记录失败'
  }
})

async function addRelation() {
  relationError.value = ''
  const current = currentBrand.value
  const related = relationBrand.value.trim()
  if (!current) {
    relationError.value = '请先填写品牌，再添加关联'
    return
  }
  if (!related) {
    relationError.value = '请填写要关联的品牌'
    return
  }
  if (related === current) {
    relationError.value = '品牌不能关联自己'
    return
  }
  try {
    await store.createBrandRelation(current, related, relationNote.value.trim())
    relationBrand.value = ''
    relationNote.value = ''
  } catch (err) {
    relationError.value = err instanceof Error ? err.message : '添加关联失败'
  }
}

async function saveRelationNote(rel: BrandRelation & { other: string }, event: Event) {
  const input = event.target as HTMLInputElement
  const note = input.value.trim()
  if (note === rel.note) {
    input.value = rel.note
    return
  }
  relationError.value = ''
  try {
    await store.updateBrandRelation(rel.id, note)
  } catch (err) {
    relationError.value = err instanceof Error ? err.message : '备注保存失败'
    input.value = rel.note
  }
}

async function removeRelation(rel: BrandRelation & { other: string }) {
  relationError.value = ''
  const ok = await askConfirm(
    `确定删除「${currentBrand.value}」与「${relationOther(rel, currentBrand.value)}」的关联吗？`,
    { title: '删除品牌关联', danger: true, confirmText: '删除' },
  )
  if (!ok) return
  try {
    await store.deleteBrandRelation(rel.id)
  } catch (err) {
    relationError.value = err instanceof Error ? err.message : '删除关联失败'
  }
}

async function removeEntry() {
  const ok = await askConfirm(`确定删除「${title.value.trim() || brand.value.trim()}」吗？此操作不可撤销。`, {
    title: '删除记录',
    danger: true,
    confirmText: '删除',
  })
  if (!ok) return
  saving.value = true
  error.value = ''
  try {
    await store.deleteEntry(entryId.value)
    await router.push('/')
  } catch (err) {
    error.value = err instanceof Error ? err.message : '删除失败'
  } finally {
    saving.value = false
  }
}

async function submit() {
  const brandName = brand.value.trim()
  const titleName = title.value.trim()
  if (!brandName && !titleName) {
    error.value = '请填写品牌或名称'
    return
  }
  saving.value = true
  error.value = ''
  try {
    // 品牌唯一：输入的品牌若与字典里已有品牌同名（忽略大小写 / 全半角），统一用字典里的写法
    const existingBrand = brandName
      ? options.value.brand.find((o) => brandKey(o.name) === brandKey(brandName))
      : undefined
    const brandValue = existingBrand ? existingBrand.name : brandName
    if (brandValue) brand.value = brandValue
    const payload: EntryInput = {
      title: titleName || (brandName ? '所有' : ''),
      brand: brandValue,
      event: event.value.trim(),
      blocked_on: blockedOn.value,
      level: level.value,
      rating: rating.value,
      note: note.value.trim(),
      reasons: selectedReasons.value,
    }
    if (isEdit.value) {
      await store.updateEntry(entryId.value, payload)
    } else {
      await store.createEntry(payload)
    }
    // 新品牌由后端自动加入品牌字典并保证名称唯一
    brandMenuOpen.value = false
    // 新建成功后清空表单，避免下一条还带着这次填的事件等内容
    if (!isEdit.value) resetForm()
    await router.push('/')
  } catch (err) {
    error.value = err instanceof Error ? err.message : '保存失败'
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="form-page">
    <div class="subhead">
      <RouterLink to="/" class="back-link">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 18l-6-6 6-6"/></svg>
        返回
      </RouterLink>
      <span class="muted">{{ isEdit ? '编辑记录' : '新记录' }}</span>
    </div>

    <h1 class="form-title">{{ isEdit ? '编辑拉黑记录' : '记一条拉黑' }}</h1>
    <p v-if="error" class="card" style="color: var(--danger)">{{ error }}</p>

    <form class="card form-section" autocomplete="off" @submit.prevent="submit">
      <div class="form-grid">
        <div class="field span-2">
          <span class="field-label">品牌</span>
          <div ref="brandCombo" class="combo">
            <input
              v-model="brand"
              class="input combo-input"
              placeholder="选填，不填则展示名称"
              maxlength="60"
              autocomplete="off"
              role="combobox"
              aria-label="品牌"
              aria-controls="brand-menu"
              :aria-expanded="brandMenuOpen && brandMenuOptions.length > 0"
              @input="onBrandInput"
              @keydown.down.prevent="toggleBrandMenu"
              @keydown.esc="brandMenuOpen = false"
              @keydown.enter="brandMenuOpen = false"
            />
            <button
              type="button"
              class="combo-toggle"
              aria-label="选择已有品牌"
              tabindex="-1"
              :disabled="!options.brand.length"
              @mousedown.prevent
              @click="toggleBrandMenu"
            >
              <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>
            </button>
            <div v-if="brandMenuOpen && brandMenuOptions.length" id="brand-menu" class="combo-menu" role="listbox">
              <button
                v-for="o in brandMenuOptions"
                :key="o.id"
                type="button"
                class="combo-option"
                :class="{ 'is-selected': brand.trim() === o.name }"
                role="option"
                :aria-selected="brand.trim() === o.name"
                @click="pickBrand(o.name)"
              >
                {{ o.name }}
              </button>
            </div>
          </div>
        </div>

        <div v-if="currentBrand" class="field span-2">
          <span class="field-label">品牌关联</span>
          <div v-if="currentRelations.length" class="relation-list">
            <div v-for="r in currentRelations" :key="r.id" class="relation-row">
              <span class="relation-brand">{{ r.other }}</span>
              <input
                class="input relation-note"
                :value="r.note"
                maxlength="300"
                placeholder="备注"
                @change="saveRelationNote(r, $event)"
              />
              <button
                type="button"
                class="icon-btn"
                aria-label="删除关联"
                @click="removeRelation(r)"
              >
                <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 7h14M9 7V4h6v3M7 7l1 13h8l1-13"/></svg>
              </button>
            </div>
          </div>
          <div class="relation-add">
            <input
              v-model="relationBrand"
              class="input"
              list="relation-brand-options"
              maxlength="60"
              placeholder="关联品牌"
              @keydown.enter.prevent="addRelation"
            />
            <datalist id="relation-brand-options">
              <option v-for="o in relatedBrandOptions" :key="o.id" :value="o.name" />
            </datalist>
            <input
              v-model="relationNote"
              class="input"
              maxlength="300"
              placeholder="备注"
              @keydown.enter.prevent="addRelation"
            />
            <button
              type="button"
              class="btn btn-ghost"
              :disabled="!currentBrand || !relationBrand.trim() || relationBrand.trim() === currentBrand"
              @click="addRelation"
            >
              添加关联
            </button>
          </div>
          <span v-if="relationError" class="field-error">{{ relationError }}</span>
        </div>

        <label class="field span-2">
          <span class="field-label">名称</span>
          <input v-model="title" class="input" maxlength="120" placeholder="有品牌时留空默认为「所有」" />
        </label>

        <div class="field span-2">
          <span class="field-label">事件</span>
          <div class="chip-row">
            <button
              v-for="e in eventChoices"
              :key="e.name"
              type="button"
              class="chip"
              :class="{ 'is-active': event === e.name }"
              @click="pickEvent(e.name)"
            >
              {{ e.name }}
            </button>
            <button type="button" class="chip chip-add" aria-label="添加新事件" @click="startNewEvent">＋</button>
          </div>
          <div v-if="addingEvent" class="input-row" style="margin-top: 4px">
            <input
              :key="eventOpenKey"
              :ref="setEventInputEl"
              :value="newEvent"
              class="input"
              maxlength="200"
              placeholder="新事件"
              autocomplete="off"
              autocapitalize="off"
              autocorrect="off"
              spellcheck="false"
              @input="onNewEventInput"
              @beforeinput="markEventTyping"
              @keydown="onEventKeydown"
              @compositionstart="markEventTyping"
              @paste="markEventTyping"
            />
            <button type="button" class="btn btn-ghost" @click="confirmNewEvent">确定</button>
          </div>
        </div>

        <div class="field span-2">
          <span class="field-label">拉黑原因</span>
          <div class="chip-row">
            <button
              v-for="r in reasonChoices"
              :key="r.name"
              type="button"
              class="chip"
              :class="{ 'is-active': selectedReasons.includes(r.name) }"
              @click="toggleReason(r.name)"
            >
              {{ r.name }}
              <span v-if="r.count" class="chip-count">{{ r.count }}</span>
            </button>
            <button type="button" class="chip chip-add" aria-label="添加新原因" @click="startNewReason">＋</button>
          </div>
          <div v-if="addingReason" class="input-row" style="margin-top: 4px">
            <input
              :key="reasonOpenKey"
              :ref="setReasonInputEl"
              :value="newReason"
              class="input"
              maxlength="60"
              placeholder="新原因"
              autocomplete="off"
              autocapitalize="off"
              autocorrect="off"
              spellcheck="false"
              @input="onNewReasonInput"
              @beforeinput="markReasonTyping"
              @keydown="onReasonKeydown"
              @compositionstart="markReasonTyping"
              @paste="markReasonTyping"
            />
            <button type="button" class="btn btn-ghost" @click="confirmNewReason">确定</button>
          </div>
        </div>

        <div class="field span-2">
          <span class="field-label">拉黑等级</span>
          <SegmentedControl v-model="levelModel" :options="levelOptions" label="拉黑等级" wrap class="level-seg" />
        </div>

        <div class="field">
          <span class="field-label">踩雷指数</span>
          <div class="rating-stars">
            <button
              v-for="i in 5"
              :key="i"
              type="button"
              class="rating-star-btn"
              :class="{ 'is-on': starFill(i) >= 0.5, 'is-half': starFill(i) === 0.5 }"
              :aria-label="`${i} 星，双击设为 ${i - 0.5} 星`"
              :title="`单击 ${i} 星，双击 ${i - 0.5} 星`"
              @click="onStarClick(i, $event)"
              @dblclick="setHalfStar(i)"
            >
              <span class="star-stack" aria-hidden="true">
                <span class="star-empty">★</span>
                <span class="star-filled" :style="{ width: starFill(i) * 100 + '%' }">★</span>
              </span>
            </button>
          </div>
        </div>

        <label class="field">
          <span class="field-label">拉黑日期</span>
          <input v-model="blockedOn" class="input" type="date" />
        </label>

        <label class="field span-2">
          <span class="field-label">备注</span>
          <textarea v-model="note" class="textarea" style="min-height: 64px" maxlength="1000"></textarea>
        </label>
      </div>

      <div class="form-footer">
        <button
          v-if="isEdit"
          type="button"
          class="btn btn-danger"
          style="margin-right: auto"
          :disabled="saving"
          @click="removeEntry"
        >
          删除
        </button>
        <button type="submit" class="btn btn-primary" :disabled="saving">
          {{ saving ? '保存中…' : isEdit ? '保存修改' : '记下来' }}
        </button>
      </div>
    </form>
  </div>
</template>
