<!--
  应用外壳：宽屏侧栏常驻，窄屏侧栏抽屉 + 底部 tab 栏 + 右下角悬浮新建按钮。
  宽窄只由 CSS 决定，组件不判断屏宽。
-->
<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { RouterLink, RouterView, useRoute } from 'vue-router'

import ConfirmDialog from '@/components/ConfirmDialog.vue'
import SideBar from '@/components/SideBar.vue'
import TabBar from '@/components/TabBar.vue'
import { useBlacklistStore } from '@/stores/blacklist'

const route = useRoute()
const store = useBlacklistStore()
const showChrome = computed(() => !route.meta.hideChrome)
const showTab = computed(() => !route.meta.hideTab)

const sideOpen = ref(false)
const closeSide = () => (sideOpen.value = false)

watch(() => route.fullPath, closeSide)

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape') closeSide()
}

onMounted(() => {
  window.addEventListener('keydown', onKeydown)
  void store.fetchOptions()
  void store.fetchStats()
})
onUnmounted(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <div class="app-shell">
    <SideBar v-if="showTab" :open="sideOpen" @close="closeSide" />

    <div class="app-col">
      <header v-if="showChrome" class="topbar glass">
        <div class="topbar-left">
          <button
            v-if="showTab"
            type="button"
            class="side-toggle"
            aria-label="打开侧栏"
            @click="sideOpen = true"
          >
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M4 6.5h16M4 12h16M4 17.5h10" />
            </svg>
          </button>
          <RouterLink to="/" class="brand">BuList</RouterLink>
        </div>
        <span class="brand-hint">记踩雷 · 不重蹈</span>
      </header>

      <main class="app-main" :class="{ 'with-tab': showTab, 'no-chrome': !showChrome }">
        <!-- 按路径加 key：新建 / 编辑共用 EntryEditView，避免路由切换时复用实例导致上次的表单内容残留 -->
        <RouterView v-slot="{ Component, route: current }">
          <component :is="Component" :key="current.path" />
        </RouterView>
      </main>
    </div>

    <TabBar v-if="showTab" />

    <RouterLink v-if="showTab" to="/entry/new" class="fab" aria-label="记一条拉黑">
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M12 5v14M5 12h14" />
      </svg>
    </RouterLink>

    <Transition name="mask">
      <div v-if="sideOpen" class="side-mask" @click="closeSide"></div>
    </Transition>

    <ConfirmDialog />
  </div>
</template>
