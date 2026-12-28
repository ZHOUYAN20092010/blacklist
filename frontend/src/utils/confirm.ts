/** 全局确认弹窗：各页面 await confirm('...') 即可，App.vue 挂一次 ConfirmDialog。 */
import { ref } from 'vue'

export interface ConfirmState {
  open: boolean
  title: string
  message: string
  danger: boolean
  confirmText: string
}

export const confirmState = ref<ConfirmState>({
  open: false,
  title: '请确认',
  message: '',
  danger: false,
  confirmText: '确定',
})

let resolver: ((value: boolean) => void) | null = null

export function askConfirm(
  message: string,
  options: { title?: string; danger?: boolean; confirmText?: string } = {},
): Promise<boolean> {
  if (resolver) resolver(false)
  confirmState.value = {
    open: true,
    title: options.title ?? '请确认',
    message,
    danger: Boolean(options.danger),
    confirmText: options.confirmText ?? '确定',
  }
  return new Promise((resolve) => {
    resolver = resolve
  })
}

export function settleConfirm(result: boolean) {
  confirmState.value.open = false
  const fn = resolver
  resolver = null
  fn?.(result)
}
