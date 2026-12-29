<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { storeToRefs } from 'pinia'

import { api } from '@/api/client'
import { LEVELS, relationOther, relationsFor, splitNames } from '@/data/options'
import { useBlacklistStore } from '@/stores/blacklist'
import type { BrandRelation, Entry, EntryInput, OptionKind } from '@/types'
import { askConfirm } from '@/utils/confirm'

const route = useRoute()
const router = useRouter()
const store = useBlacklistStore()
const { options, events, brandRelations } = storeToRefs(store)

const isEdit = computed(() => route.name === 'entry-edit')
const entryId = computed(() => (isEdit.value ? Number(route.params.id) : 0))

const title = ref('')
const brand = ref('')
const event = ref('')
const addingEvent = ref(false)
const newEvent = ref('')
const eventInput = ref<HTMLInputElement | null>(null)
const blockedOn = ref(new Date().toISOString().slice(0, 10))
const level = ref(2)
const rating = ref(0)
const note = ref('')
const selectedReasons = ref<string[]>([])
const reasonInput = ref('')
const saving = ref(false)
const error = ref('')

// 事件：新建记录时不沿用历史事件，事件区从空白开始、本次添加的才展示；
// 编辑已有记录时才列出历史事件供直接点选（点 + 可新增，单条记录一个事件）。
const eventChoices = computed(() => {
  const current = event.value.trim()
  if (!isEdit.value) return current ? [{ name: current, count: 0 }] : []
  const list = [...events.value]
  if (current && !list.some((e) => e.name === current)) list.unshift({ name: current, count: 0 })
  return list
})

function pickEvent(name: string) {
  event.value = event.value === name ? '' : name
}

// 每次点 ＋ 打开「新事件」输入框都必须是空白的：
// 浏览器 / 输入法会在输入框出现或聚焦的瞬间把上次输入的文本自动填进来，
// 导致直接点确定又加了一遍上次的事件。这里用序列号 + 输入标记做兜底清理。
let eventTyping = false
let eventOpenSeq = 0
// 每次打开都换一个全新的 input 节点，并且未真正敲键盘前收到任何自动填充/回填都立刻清掉
const eventOpenKey = ref(0)

function markEventTyping() {
  eventTyping = true
}

function onNewEventInput(ev: Event) {
  if (eventTyping) return
  const el = ev.target as HTMLInputElement
  if (el.value) {
    el.value = ''
    newEvent.value = ''
  }
}

function startNewEvent() {
  addingEvent.value = true
  newEvent.value = ''
  eventTyping = false
  eventOpenKey.value++
  const seq = ++eventOpenSeq
  void nextTick(() => {
    const el = eventInput.value
    if (!el) return
    el.value = ''
    el.focus()
    const wipe = () => {
      if (seq !== eventOpenSeq || eventTyping || !eventInput.value) return
      if (el.value) {
        el.value = ''
        newEvent.value = ''
      }
    }
    requestAnimationFrame(wipe)
    window.setTimeout(wipe, 80)
    window.setTimeout(wipe, 260)
    window.setTimeout(wipe, 600)
  })
}

function closeNewEvent() {
  eventOpenSeq++
  addingEvent.value = false
  newEvent.value = ''
}

function confirmNewEvent() {
  const name = newEvent.value.trim()
  if (name) event.value = name
  closeNewEvent()
}

/** 保存成功后把表单恢复到初始状态，保证下一条从空白开始 */
function resetForm() {
  title.value = ''
  brand.value = ''
  event.value = ''
  closeNewEvent()
  blockedOn.value = new Date().toISOString().slice(0, 10)
  level.value = 2
  rating.value = 0
  note.value = ''
  selectedReasons.value = []
  reasonInput.value = ''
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
  await Promise.all([store.fetchOptions(), store.fetchBrandRelations()])
  void store.fetchEvents()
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

function toggleReason(name: string) {
  const idx = selectedReasons.value.indexOf(name)
  if (idx >= 0) selectedReasons.value.splice(idx, 1)
  else selectedReasons.value.push(name)
}

function addCustomReason() {
  const name = reasonInput.value.trim()
  if (!name) return
  if (!selectedReasons.value.includes(name)) selectedReasons.value.push(name)
  reasonInput.value = ''
}

/** 新填的品牌 / 原因自动进字典，下次下拉就能直接选 */
async function ensureOption(kind: OptionKind, name: string) {
  if (!name) return
  if (options.value[kind].some((o) => o.name === name)) return
  try {
    await store.createOption(kind, name)
  } catch {
    /* 并发或已存在，不阻塞保存 */
  }
}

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

async function submit() {
  const brandName = brand.value.trim()
  const titleName = title.value.trim()
  if (!brandName && !titleName) {
    error.value = '请填写品牌或名称'
    return
  }
  if (reasonInput.value.trim()) addCustomReason()
  saving.value = true
  error.value = ''
  try {
    const payload: EntryInput = {
      title: titleName || (brandName ? '所有' : ''),
      brand: brandName,
      event: event.value.trim(),
      blocked_on: blockedOn.value,
      level: level.value,
      rating: rating.value,
      note: note.value.trim(),
      reasons: selectedReasons.value,
    }
    let id: number
    if (isEdit.value) {
      await store.updateEntry(entryId.value, payload)
      id = entryId.value
    } else {
      const created = await store.createEntry(payload)
      id = created.id
    }
    // 同步自定义字典
    await Promise.all([
      ensureOption('brand', brand.value.trim()),
      ...selectedReasons.value.map((r) => ensureOption('reason', r)),
    ])
    // 新建成功后清空表单，避免下一条还带着这次填的事件等内容
    if (!isEdit.value) resetForm()
    await router.push(`/entry/${id}`)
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
      <RouterLink :to="isEdit ? `/entry/${entryId}` : '/'" class="back-link">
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
          <input
            v-model="brand"
            class="input"
            list="brand-options"
            maxlength="60"
            placeholder="选填，不填则展示名称"
          />
          <datalist id="brand-options">
            <option v-for="o in options.brand" :key="o.id" :value="o.name" />
          </datalist>
          <div v-if="options.brand.length" class="chip-row" style="margin-top: 4px">
            <button
              v-for="o in options.brand"
              :key="o.id"
              type="button"
              class="chip"
              :class="{ 'is-active': brand === o.name }"
              @click="brand = o.name"
            >
              {{ o.name }}
            </button>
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
          <span v-if="!isEdit && !eventChoices.length && !addingEvent" class="muted" style="font-size: 13px">
            新建记录不沿用以前的事件，点 ＋ 添加本次事件
          </span>
          <div v-if="addingEvent" class="input-row" style="margin-top: 4px">
            <input
              :key="eventOpenKey"
              ref="eventInput"
              v-model="newEvent"
              class="input"
              maxlength="200"
              placeholder="新事件"
              autocomplete="off"
              autocapitalize="off"
              autocorrect="off"
              spellcheck="false"
              @input="onNewEventInput"
              @beforeinput="markEventTyping"
              @keydown="markEventTyping"
              @compositionstart="markEventTyping"
              @paste="markEventTyping"
              @keydown.enter.prevent="confirmNewEvent"
              @keydown.esc="closeNewEvent"
            />
            <button type="button" class="btn btn-ghost" @click="confirmNewEvent">确定</button>
          </div>
        </div>

        <div class="field span-2">
          <span class="field-label">拉黑原因</span>
          <div class="chip-row">
            <button
              v-for="o in options.reason"
              :key="o.id"
              type="button"
              class="chip"
              :class="{ 'is-active': selectedReasons.includes(o.name) }"
              @click="toggleReason(o.name)"
            >
              {{ o.name }}
              <span v-if="o.count" class="chip-count">{{ o.count }}</span>
            </button>
            <button
              v-for="r in selectedReasons.filter((r) => !options.reason.some((o) => o.name === r))"
              :key="r"
              type="button"
              class="chip is-active"
              @click="toggleReason(r)"
            >
              {{ r }} ×
            </button>
          </div>
          <div class="input-row" style="margin-top: 4px">
            <input
              v-model="reasonInput"
              class="input"
              maxlength="60"
              placeholder="自定义原因"
              @keydown.enter.prevent="addCustomReason"
            />
            <button type="button" class="btn btn-ghost" @click="addCustomReason">添加</button>
          </div>
        </div>

        <div class="field span-2">
          <span class="field-label">拉黑等级</span>
          <div class="chip-row">
            <button
              v-for="l in LEVELS"
              :key="l.value"
              type="button"
              class="chip"
              :class="{ 'is-active': level === l.value }"
              @click="level = l.value"
            >
              {{ l.label }} · {{ l.short }}
            </button>
          </div>
        </div>

        <div class="field">
          <span class="field-label">踩雷指数</span>
          <div class="rating-stars">
            <button
              v-for="i in 5"
              :key="i"
              type="button"
              class="rating-star-btn"
              :class="{ 'is-on': i <= rating }"
              :aria-label="`${i} 星`"
              @click="rating = rating === i ? 0 : i"
            >
              ★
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
        <button type="submit" class="btn btn-primary" :disabled="saving">
          {{ saving ? '保存中…' : isEdit ? '保存修改' : '记下来' }}
        </button>
      </div>
    </form>
  </div>
</template>
