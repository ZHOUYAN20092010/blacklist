<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { storeToRefs } from 'pinia'

import { OPTION_TABS } from '@/data/options'
import { useBlacklistStore } from '@/stores/blacklist'
import type { BrandRelation, OptionItem, OptionKind } from '@/types'
import { askConfirm } from '@/utils/confirm'

const store = useBlacklistStore()
const { options, brandRelations } = storeToRefs(store)

const activeTab = ref<OptionKind>('brand')
const newName = ref('')
const editingId = ref<number | null>(null)
const editingName = ref('')
const error = ref('')
const toast = ref('')

// 品牌关联管理
const relFrom = ref('')
const relTo = ref('')
const relNote = ref('')
const relError = ref('')

const current = computed(() => options.value[activeTab.value] ?? [])
const tabMeta = computed(() => OPTION_TABS.find((t) => t.kind === activeTab.value)!)

onMounted(() => void store.refreshMeta())

function showToast(msg: string) {
  toast.value = msg
  setTimeout(() => (toast.value = ''), 2200)
}

function switchTab(kind: OptionKind) {
  activeTab.value = kind
  editingId.value = null
  error.value = ''
}

async function add() {
  const name = newName.value.trim()
  if (!name) return
  error.value = ''
  try {
    await store.createOption(activeTab.value, name)
    newName.value = ''
    showToast(`已添加「${name}」`)
  } catch (err) {
    error.value = err instanceof Error ? err.message : '添加失败'
  }
}

function startEdit(item: OptionItem) {
  editingId.value = item.id
  editingName.value = item.name
  error.value = ''
}

async function saveEdit(item: OptionItem) {
  const name = editingName.value.trim()
  if (!name) return
  error.value = ''
  try {
    await store.updateOption(activeTab.value, item.id, name)
    editingId.value = null
    showToast('已改名，关联记录同步更新')
  } catch (err) {
    error.value = err instanceof Error ? err.message : '改名失败'
  }
}

async function remove(item: OptionItem) {
  error.value = ''
  const ok = await askConfirm(`确定删除「${item.name}」吗？`, {
    title: '删除选项',
    danger: true,
    confirmText: '删除',
  })
  if (!ok) return
  try {
    await store.deleteOption(activeTab.value, item.id)
    showToast('已删除')
  } catch (err) {
    error.value = err instanceof Error ? err.message : '删除失败'
  }
}

async function addRelation() {
  relError.value = ''
  const from = relFrom.value.trim()
  const to = relTo.value.trim()
  if (!from || !to) {
    relError.value = '请填写要关联的两个品牌'
    return
  }
  if (from === to) {
    relError.value = '品牌不能关联自己'
    return
  }
  try {
    await store.createBrandRelation(from, to, relNote.value.trim())
    relFrom.value = ''
    relTo.value = ''
    relNote.value = ''
    showToast(`已关联「${from}」与「${to}」`)
  } catch (err) {
    relError.value = err instanceof Error ? err.message : '添加关联失败'
  }
}

async function saveRelNote(item: BrandRelation, event: Event) {
  const input = event.target as HTMLInputElement
  const note = input.value.trim()
  if (note === item.note) {
    input.value = item.note
    return
  }
  relError.value = ''
  try {
    await store.updateBrandRelation(item.id, note)
    showToast('备注已保存')
  } catch (err) {
    relError.value = err instanceof Error ? err.message : '备注保存失败'
    input.value = item.note
  }
}

async function removeRelation(item: BrandRelation) {
  relError.value = ''
  const ok = await askConfirm(`确定删除「${item.brand_a}」与「${item.brand_b}」的关联吗？`, {
    title: '删除品牌关联',
    danger: true,
    confirmText: '删除',
  })
  if (!ok) return
  try {
    await store.deleteBrandRelation(item.id)
    showToast('已删除关联')
  } catch (err) {
    relError.value = err instanceof Error ? err.message : '删除关联失败'
  }
}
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
      <p class="page-kicker">CUSTOM DICTIONARY</p>
      <h1 class="hero-title">自定义字典</h1>
      <p class="hero-sub">品牌、拉黑原因都由你定；品牌之间可建立关联并写备注；改名会联动已有记录与关联，删除前会检查引用。事件随每条记录直接填写。</p>
    </section>

    <div class="filter-scroll">
      <button
        v-for="t in OPTION_TABS"
        :key="t.kind"
        type="button"
        class="chip"
        :class="{ 'is-active': activeTab === t.kind }"
        @click="switchTab(t.kind)"
      >
        {{ t.label }}
        <span class="chip-count">{{ options[t.kind].length }}</span>
      </button>
    </div>

    <p v-if="error" class="card" style="color: var(--danger)">{{ error }}</p>

    <section class="card option-card">
      <div class="option-card-head">
        <h3>{{ tabMeta.label }}</h3>
        <span class="muted">{{ current.length }} 项 · 数字为使用次数</span>
      </div>

      <div class="input-row">
        <input
          v-model="newName"
          class="input"
          maxlength="60"
          :placeholder="tabMeta.placeholder"
          @keydown.enter.prevent="add"
        />
        <button type="button" class="btn btn-primary" @click="add">添加</button>
      </div>

      <div v-if="!current.length" class="option-empty">
        还没有{{ tabMeta.label }}，在上面输入框里加一个吧。
      </div>
      <div v-else class="option-list">
        <div
          v-for="item in current"
          :key="item.id"
          class="option-row"
          :class="{ 'is-editing': editingId === item.id }"
        >
          <template v-if="editingId === item.id">
            <input
              v-model="editingName"
              class="input"
              maxlength="60"
              @keydown.enter.prevent="saveEdit(item)"
              @keydown.esc="editingId = null"
            />
            <button type="button" class="btn btn-sm btn-primary" @click="saveEdit(item)">保存</button>
            <button type="button" class="btn btn-sm btn-ghost" @click="editingId = null">取消</button>
          </template>
          <template v-else>
            <span class="option-row-name">{{ item.name }}</span>
            <span class="muted">{{ item.count }} 次</span>
            <button type="button" class="icon-btn" aria-label="改名" @click="startEdit(item)">
              <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 20h4l10-10-4-4L4 16zM14 6l4 4"/></svg>
            </button>
            <button type="button" class="icon-btn" aria-label="删除" @click="remove(item)">
              <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 7h14M9 7V4h6v3M7 7l1 13h8l1-13"/></svg>
            </button>
          </template>
        </div>
      </div>
    </section>

    <section v-if="activeTab === 'brand'" class="card option-card">
      <div class="option-card-head">
        <h3>品牌关联</h3>
        <span class="muted">{{ brandRelations.length }} 组 · 关联对所有同品牌记录生效</span>
      </div>
      <p v-if="relError" class="field-error">{{ relError }}</p>

      <div class="relation-add relation-add-dict">
        <input
          v-model="relFrom"
          class="input"
          list="rel-from-options"
          maxlength="60"
          placeholder="品牌 A"
          @keydown.enter.prevent="addRelation"
        />
        <datalist id="rel-from-options">
          <option v-for="o in options.brand" :key="o.id" :value="o.name" />
        </datalist>
        <span class="relation-link-mark">↔</span>
        <input
          v-model="relTo"
          class="input"
          list="rel-to-options"
          maxlength="60"
          placeholder="品牌 B"
          @keydown.enter.prevent="addRelation"
        />
        <datalist id="rel-to-options">
          <option v-for="o in options.brand" :key="o.id" :value="o.name" />
        </datalist>
        <input
          v-model="relNote"
          class="input"
          maxlength="300"
          placeholder="关联备注（选填），如：同一集团旗下"
          @keydown.enter.prevent="addRelation"
        />
        <button
          type="button"
          class="btn btn-primary"
          :disabled="!relFrom.trim() || !relTo.trim() || relFrom.trim() === relTo.trim()"
          @click="addRelation"
        >
          添加关联
        </button>
      </div>

      <div v-if="!brandRelations.length" class="option-empty">
        还没有品牌关联。填写两个品牌和备注，说明它们之间的关系（同一公司、换壳重来等）。
      </div>
      <div v-else class="option-list">
        <div v-for="item in brandRelations" :key="item.id" class="relation-option-row">
          <div class="relation-option-head">
            <span class="relation-pair">{{ item.brand_a }} ↔ {{ item.brand_b }}</span>
            <button type="button" class="icon-btn" aria-label="删除关联" @click="removeRelation(item)">
              <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 7h14M9 7V4h6v3M7 7l1 13h8l1-13"/></svg>
            </button>
          </div>
          <input
            class="input relation-note"
            :value="item.note"
            maxlength="300"
            placeholder="自定义备注（失焦自动保存）"
            @change="saveRelNote(item, $event)"
          />
        </div>
      </div>
    </section>

    <Transition name="mask">
      <div v-if="toast" class="toast">{{ toast }}</div>
    </Transition>
  </div>
</template>
