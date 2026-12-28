<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { storeToRefs } from 'pinia'

import { api } from '@/api/client'
import { LEVELS, relationOther, relationsFor, splitNames } from '@/data/options'
import { useBlacklistStore } from '@/stores/blacklist'
import type { BrandRelation, Entry, EntryInput, OptionKind } from '@/types'
import { assetUrl } from '@/utils/base'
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
const blockedOn = ref(new Date().toISOString().slice(0, 10))
const level = ref(2)
const rating = ref(0)
const note = ref('')
const selectedReasons = ref<string[]>([])
const reasonInput = ref('')
const image = ref('')
const pendingFile = ref<File | null>(null)
const previewUrl = ref('')
const saving = ref(false)
const error = ref('')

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

const preview = computed(() => previewUrl.value || assetUrl(image.value))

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
    image.value = item.image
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

function onFileChange(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  pendingFile.value = file
  if (previewUrl.value) URL.revokeObjectURL(previewUrl.value)
  previewUrl.value = URL.createObjectURL(file)
}

async function clearImage() {
  pendingFile.value = null
  if (previewUrl.value) URL.revokeObjectURL(previewUrl.value)
  previewUrl.value = ''
  if (isEdit.value && image.value) {
    await store.removeCover(entryId.value)
    image.value = ''
  }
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
  if (!brand.value.trim()) {
    error.value = '请填写品牌'
    return
  }
  if (reasonInput.value.trim()) addCustomReason()
  saving.value = true
  error.value = ''
  try {
    const payload: EntryInput = {
      title: title.value.trim() || '所有',
      brand: brand.value.trim(),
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
    if (pendingFile.value) {
      await store.uploadCover(id, pendingFile.value)
    }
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

    <form class="card form-section" @submit.prevent="submit">
      <div class="form-grid">
        <div class="field span-2">
          <span class="field-label">品牌 *（可自定义）</span>
          <input
            v-model="brand"
            class="input"
            list="brand-options"
            maxlength="60"
            placeholder="选择已有品牌，或直接输入新品牌"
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
          <span class="field-hint">输入新品牌保存后会自动加入品牌字典</span>
        </div>

        <div class="field span-2">
          <span class="field-label">品牌关联（选填）</span>
          <div v-if="!currentBrand" class="field-hint">先填写品牌，再给它关联其他品牌并写备注</div>
          <template v-else>
            <div v-if="currentRelations.length" class="relation-list">
              <div v-for="r in currentRelations" :key="r.id" class="relation-row">
                <span class="relation-brand">{{ r.other }}</span>
                <input
                  class="input relation-note"
                  :value="r.note"
                  maxlength="300"
                  placeholder="自定义备注，如：同一集团旗下 / 换壳重来"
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
                placeholder="关联品牌，例如：某乳业"
                @keydown.enter.prevent="addRelation"
              />
              <datalist id="relation-brand-options">
                <option v-for="o in relatedBrandOptions" :key="o.id" :value="o.name" />
              </datalist>
              <input
                v-model="relationNote"
                class="input"
                maxlength="300"
                placeholder="关联备注（选填）"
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
            <span class="field-hint">品牌关联对所有同品牌记录生效，可备注关系（如同一公司、换包装重卖）</span>
          </template>
          <span v-if="relationError" class="field-error">{{ relationError }}</span>
        </div>

        <label class="field span-2">
          <span class="field-label">名称（选填）</span>
          <input v-model="title" class="input" maxlength="120" placeholder="具体商品 / 店铺名，留空默认为「所有」" />
          <span class="field-hint">留空表示拉黑该品牌下的所有商品</span>
        </label>

        <label class="field span-2">
          <span class="field-label">事件（为什么拉黑）</span>
          <input
            v-model="event"
            class="input"
            list="event-options"
            maxlength="200"
            placeholder="例如：喝完半小时拉肚子 / 吃出异物 / 售后不处理"
          />
          <datalist id="event-options">
            <option v-for="e in events" :key="e.name" :value="e.name" />
          </datalist>
          <span class="field-hint">每次踩雷记一条事件，之后再逐条添加；输入时会提示以前写过的事件</span>
        </label>

        <div class="field span-2">
          <span class="field-label">拉黑原因（可多选 / 自定义）</span>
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
              placeholder="自定义原因，例如：喝完拉肚子"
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
          <textarea v-model="note" class="textarea" style="min-height: 64px" maxlength="1000" placeholder="退货情况、替代推荐等"></textarea>
        </label>

        <div class="field span-2">
          <span class="field-label">图片（选填，5MB 内）</span>
          <div class="upload-box">
            <div v-if="preview" class="cover-preview"><img :src="preview" alt="预览" /></div>
            <div class="upload-actions">
              <label class="btn btn-sm btn-ghost">
                选择图片
                <input type="file" accept="image/*" @change="onFileChange" />
              </label>
              <button v-if="preview" type="button" class="btn btn-sm btn-ghost" @click="clearImage">
                移除图片
              </button>
            </div>
          </div>
        </div>
      </div>

      <div class="form-footer">
        <button type="submit" class="btn btn-primary" :disabled="saving">
          {{ saving ? '保存中…' : isEdit ? '保存修改' : '记下来' }}
        </button>
      </div>
    </form>
  </div>
</template>
