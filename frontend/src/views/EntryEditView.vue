<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { storeToRefs } from 'pinia'

import { api } from '@/api/client'
import { LEVELS, splitNames } from '@/data/options'
import { useBlacklistStore } from '@/stores/blacklist'
import type { Entry, EntryInput, OptionKind } from '@/types'
import { assetUrl } from '@/utils/base'

const route = useRoute()
const router = useRouter()
const store = useBlacklistStore()
const { options } = storeToRefs(store)

const isEdit = computed(() => route.name === 'entry-edit')
const entryId = computed(() => (isEdit.value ? Number(route.params.id) : 0))

const title = ref('')
const brand = ref('')
const category = ref('')
const channel = ref('')
const price = ref('')
const blockedOn = ref(new Date().toISOString().slice(0, 10))
const level = ref(2)
const rating = ref(0)
const tags = ref('')
const detail = ref('')
const note = ref('')
const selectedReasons = ref<string[]>([])
const reasonInput = ref('')
const image = ref('')
const pendingFile = ref<File | null>(null)
const previewUrl = ref('')
const saving = ref(false)
const error = ref('')

const preview = computed(() => previewUrl.value || assetUrl(image.value))

onMounted(async () => {
  await store.fetchOptions()
  if (!isEdit.value) return
  try {
    const item = await api.get<Entry>(`/api/entries/${entryId.value}`)
    title.value = item.title
    brand.value = item.brand
    category.value = item.category
    channel.value = item.channel
    price.value = item.price
    blockedOn.value = item.blocked_on
    level.value = item.level || 2
    rating.value = item.rating || 0
    tags.value = item.tags
    detail.value = item.detail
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

/** 新填的品牌 / 原因 / 分类 / 渠道自动进字典，下次下拉就能直接选 */
async function ensureOption(kind: OptionKind, name: string) {
  if (!name) return
  if (options.value[kind].some((o) => o.name === name)) return
  try {
    await store.createOption(kind, name)
  } catch {
    /* 并发或已存在，不阻塞保存 */
  }
}

async function submit() {
  if (!title.value.trim() && !brand.value.trim()) {
    error.value = '请至少填写名称或品牌'
    return
  }
  if (reasonInput.value.trim()) addCustomReason()
  saving.value = true
  error.value = ''
  try {
    const payload: EntryInput = {
      title: title.value.trim(),
      brand: brand.value.trim(),
      category: category.value.trim(),
      channel: channel.value.trim(),
      price: price.value.trim(),
      blocked_on: blockedOn.value,
      level: level.value,
      rating: rating.value,
      tags: tags.value.trim(),
      detail: detail.value.trim(),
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
      ensureOption('category', category.value.trim()),
      ensureOption('channel', channel.value.trim()),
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
        <label class="field span-2">
          <span class="field-label">名称 *</span>
          <input v-model="title" class="input" maxlength="120" placeholder="商品名 / 店铺名，例如：草莓酸奶" />
        </label>

        <div class="field span-2">
          <span class="field-label">品牌（可自定义）</span>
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

        <label class="field">
          <span class="field-label">分类</span>
          <input v-model="category" class="input" list="category-options" maxlength="60" placeholder="如：食品" />
          <datalist id="category-options">
            <option v-for="o in options.category" :key="o.id" :value="o.name" />
          </datalist>
        </label>

        <label class="field">
          <span class="field-label">渠道</span>
          <input v-model="channel" class="input" list="channel-options" maxlength="60" placeholder="如：电商" />
          <datalist id="channel-options">
            <option v-for="o in options.channel" :key="o.id" :value="o.name" />
          </datalist>
        </label>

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

        <label class="field">
          <span class="field-label">价格（选填）</span>
          <input v-model="price" class="input" maxlength="60" placeholder="如：29.9 元" />
        </label>

        <label class="field">
          <span class="field-label">标签（逗号分隔）</span>
          <input v-model="tags" class="input" maxlength="300" placeholder="乳制品, 复购踩雷" />
        </label>

        <label class="field span-2">
          <span class="field-label">具体踩雷经过</span>
          <textarea v-model="detail" class="textarea" maxlength="2000" placeholder="发生了什么？配料、口感、售后……写清楚方便以后避坑"></textarea>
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
