/** 应用入口：装 Pinia、装 Router、挂全局样式、挂载。 */
import { createPinia } from 'pinia'
import { createApp } from 'vue'

import App from './App.vue'
import router from './router'
import './style.css'

const app = createApp(App)

app.use(createPinia())
app.use(router)

// 嵌入 HA 时可直接指定落地页：?tab=home|options|stats|settings
const TAB_ROUTES: Record<string, string> = {
  home: '/',
  options: '/options',
  stats: '/stats',
  settings: '/settings',
}
const entry = TAB_ROUTES[new URLSearchParams(location.search).get('tab') ?? '']
if (entry && entry !== location.pathname) {
  void router.replace(entry)
}

app.mount('#app')

// HA ingress / iframe 里顶部安全区由外层让开，避免多出一大块空白
if (window.self !== window.top) {
  document.documentElement.classList.add('is-embedded')
}
