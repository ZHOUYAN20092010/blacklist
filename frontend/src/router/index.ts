/**
 * 路由表。
 * 【加页面】建 src/views/XxxView.vue → 在这里加一条懒加载路由。
 * meta.hideChrome / hideTab 用来在表单、详情等全屏页隐藏顶栏与底部导航。
 */
import { createRouter, createWebHistory } from 'vue-router'

import { INGRESS_PREFIX } from '@/utils/base'

const router = createRouter({
  // ingress 面板下页面前缀是 /api/hassio_ingress/<token>，路由 base 必须跟着走
  history: createWebHistory(INGRESS_PREFIX || '/'),
  routes: [
    { path: '/', name: 'home', component: () => import('@/views/HomeView.vue'), meta: { title: 'BuList' } },
    {
      path: '/entry/new',
      name: 'entry-new',
      component: () => import('@/views/EntryEditView.vue'),
      meta: { title: '记一条拉黑', hideChrome: true, hideTab: true },
    },
    {
      path: '/entry/:id',
      name: 'entry-detail',
      component: () => import('@/views/EntryDetailView.vue'),
      meta: { title: '记录详情', hideChrome: true, hideTab: true },
    },
    {
      path: '/entry/:id/edit',
      name: 'entry-edit',
      component: () => import('@/views/EntryEditView.vue'),
      meta: { title: '编辑记录', hideChrome: true, hideTab: true },
    },
    { path: '/options', name: 'options', component: () => import('@/views/OptionsView.vue'), meta: { title: '自定义字典' } },
    { path: '/stats', name: 'stats', component: () => import('@/views/StatsView.vue'), meta: { title: '统计' } },
    { path: '/settings', name: 'settings', component: () => import('@/views/SettingsView.vue'), meta: { title: '设置' } },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
  scrollBehavior: () => ({ top: 0 }),
})

router.afterEach((to) => {
  const title = to.meta.title as string | undefined
  document.title = title ? `${title} · BuList` : 'BuList · 拉黑记录'
})

export default router
