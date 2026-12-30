<!-- 底部四栏导航：记录 / 字典 / 统计 / 设置；选中滑块随切换滑动并淡入，重复点击当前项轻微震动 -->
<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'

const route = useRoute()

const tabs = [
  { to: '/', label: '记录', icon: 'M12 3.5l8.5 4.2v5.1c0 4.6-3.4 7.6-8.5 9.2-5.1-1.6-8.5-4.6-8.5-9.2V7.7zM9 12l2 2 4-4' },
  { to: '/options', label: '字典', icon: 'M4 6h16M4 12h16M4 18h10M17 16v5M14.5 18.5h5' },
  { to: '/stats', label: '统计', icon: 'M5 19V11M10 19V5M15 19v-6M20 19V8' },
  { to: '/settings', label: '设置', icon: 'M4 7h16M4 12h16M4 17h16M9 5v4M15 10v4M7 15v4' },
]

const active = computed(() => (route.path.startsWith('/entry/') ? '/' : route.path))

const bar = ref<HTMLElement | null>(null)
const indicator = ref({ left: 0, top: 0, width: 0, height: 0, ready: false })
const fading = ref(false)
const shaking = ref(false)
let observer: ResizeObserver | undefined
let fadeTimer: ReturnType<typeof setTimeout> | undefined
let shakeTimer: ReturnType<typeof setTimeout> | undefined
let frame = 0

function measure() {
  const el = bar.value
  if (!el) return
  const index = tabs.findIndex((t) => t.to === active.value)
  const link = el.querySelectorAll<HTMLElement>('a.tab')[index]
  if (!link) return
  indicator.value = {
    left: link.offsetLeft,
    top: link.offsetTop,
    width: link.offsetWidth,
    height: link.offsetHeight,
    ready: true,
  }
}

function triggerFade() {
  fading.value = false
  if (fadeTimer) clearTimeout(fadeTimer)
  // 先移除动画类，下一帧再加回，保证每次都从半透明渐变到不透明
  requestAnimationFrame(() => {
    fading.value = true
    fadeTimer = setTimeout(() => (fading.value = false), 420)
  })
}

function shake() {
  shaking.value = false
  if (shakeTimer) clearTimeout(shakeTimer)
  cancelAnimationFrame(frame)
  frame = requestAnimationFrame(() => {
    shaking.value = true
    shakeTimer = setTimeout(() => (shaking.value = false), 460)
  })
}

function onTabClick(to: string, event: MouseEvent) {
  if (to !== active.value) return
  event.preventDefault()
  shake()
}

watch(active, () => {
  triggerFade()
  void nextTick(measure)
})

onMounted(() => {
  void nextTick(measure)
  observer = new ResizeObserver(measure)
  if (bar.value) observer.observe(bar.value)
  void document.fonts.ready.then(measure)
})
onBeforeUnmount(() => {
  observer?.disconnect()
  if (fadeTimer) clearTimeout(fadeTimer)
  if (shakeTimer) clearTimeout(shakeTimer)
  cancelAnimationFrame(frame)
})
</script>

<template>
  <nav ref="bar" class="tabbar glass" :class="{ 'is-shaking': shaking }" aria-label="主导航">
    <span
      class="tab-indicator"
      :class="{ 'is-ready': indicator.ready, 'is-fading': fading }"
      :style="{
        width: `${indicator.width}px`,
        height: `${indicator.height}px`,
        transform: `translate(${indicator.left}px, ${indicator.top}px)`,
      }"
      aria-hidden="true"
    />
    <RouterLink
      v-for="tab in tabs"
      :key="tab.to"
      :to="tab.to"
      class="tab"
      :class="{ 'is-active': active === tab.to, 'is-shaking': shaking && active === tab.to }"
      :aria-current="active === tab.to ? 'page' : undefined"
      @click="onTabClick(tab.to, $event)"
    >
      <svg viewBox="0 0 24 24" aria-hidden="true"><path :d="tab.icon" /></svg>
      <span>{{ tab.label }}</span>
    </RouterLink>
  </nav>
</template>
