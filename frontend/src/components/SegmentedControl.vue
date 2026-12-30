<!-- 单选分段控件：选中项滑块平滑滑动，支持换行（滑块跨行移动） -->
<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = defineProps<{
  options: { value: string; label: string }[]
  modelValue: string
  label?: string
  wrap?: boolean
}>()
const emit = defineEmits<{ (e: 'update:modelValue', value: string): void }>()

const root = ref<HTMLElement | null>(null)
const thumb = ref({ left: 0, top: 0, width: 0, height: 0, ready: false })
let observer: ResizeObserver | undefined

function measure() {
  const el = root.value
  if (!el) return
  const index = props.options.findIndex((o) => o.value === props.modelValue)
  const btn = el.querySelectorAll<HTMLButtonElement>('button')[index]
  if (!btn) return
  thumb.value = {
    left: btn.offsetLeft,
    top: btn.offsetTop,
    width: btn.offsetWidth,
    height: btn.offsetHeight,
    ready: true,
  }
}

onMounted(() => {
  void nextTick(measure)
  observer = new ResizeObserver(measure)
  if (root.value) observer.observe(root.value)
  void document.fonts.ready.then(measure)
})
onBeforeUnmount(() => observer?.disconnect())
watch(
  () => [props.modelValue, props.options.map((o) => o.label).join('\u0000')],
  () => void nextTick(measure),
)
</script>

<template>
  <div ref="root" class="seg seg-slide" :class="{ 'seg-wrap': wrap }" role="group" :aria-label="label">
    <span
      class="seg-thumb"
      :class="{ 'is-ready': thumb.ready }"
      :style="{
        width: `${thumb.width}px`,
        height: `${thumb.height}px`,
        transform: `translate(${thumb.left}px, ${thumb.top}px)`,
      }"
      aria-hidden="true"
    />
    <button
      v-for="opt in options"
      :key="opt.value"
      type="button"
      :class="{ 'is-active': opt.value === modelValue }"
      :aria-pressed="opt.value === modelValue"
      @click="emit('update:modelValue', opt.value)"
    >
      {{ opt.label }}
    </button>
  </div>
</template>
