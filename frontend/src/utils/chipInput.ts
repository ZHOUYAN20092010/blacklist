/**
 * 行内「新建项」输入框（事件 / 拉黑原因共用）：
 * - 每次打开都是全新的空输入框，不复用旧 DOM 节点；
 * - 只有用户真实键入的内容（keydown / beforeinput / 输入法组合 / 粘贴）才会写进 value 并被确定采用；
 * - 浏览器 / 输入法自动回填的旧文本（即使触发 input 事件）一律被忽略，未敲字直接点确定不会添加任何内容。
 */
import { nextTick, ref } from 'vue'

export function useChipInput(options: { onConfirm: (name: string) => void }) {
  const open = ref(false)
  const value = ref('')
  const openKey = ref(0)
  const inputEl = ref<HTMLInputElement | null>(null)

  let typing = false
  let seq = 0

  function setEl(el: unknown) {
    inputEl.value = el instanceof HTMLInputElement ? el : null
  }

  function reset() {
    seq++
    value.value = ''
    typing = false
  }

  function wipeIfUntyped(el: HTMLInputElement) {
    if (typing) return
    if (el.value) el.value = ''
    if (value.value) value.value = ''
  }

  function start() {
    reset()
    open.value = true
    openKey.value++
    const mySeq = seq
    void nextTick(() => {
      const el = inputEl.value
      if (!el) return
      el.value = ''
      el.focus()
      const wipe = () => {
        if (mySeq !== seq || typing || !inputEl.value) return
        wipeIfUntyped(el)
      }
      requestAnimationFrame(wipe)
      window.setTimeout(wipe, 80)
      window.setTimeout(wipe, 260)
      window.setTimeout(wipe, 600)
    })
  }

  function cancel() {
    reset()
    open.value = false
  }

  function confirm() {
    const name = typing ? value.value.trim() : ''
    cancel()
    if (name) options.onConfirm(name)
  }

  /** 真实的键入 / 组合输入 / 粘贴标记 */
  function markTyping() {
    typing = true
  }

  function onInput(ev: Event) {
    const el = ev.target as HTMLInputElement
    if (!typing) {
      el.value = ''
      value.value = ''
      return
    }
    value.value = el.value
  }

  function onKeydown(e: KeyboardEvent) {
    // 输入法组合期间的回车 / 按键交给输入法处理
    if (e.isComposing || e.keyCode === 229) return
    if (e.key === 'Enter') {
      e.preventDefault()
      confirm()
      return
    }
    if (e.key === 'Escape') {
      cancel()
      return
    }
    // Tab / Shift / 方向键等控制键不算输入，避免靠按键解除自动回填的拦截
    if (e.key.length === 1 || e.key === 'Backspace' || e.key === 'Delete') typing = true
  }

  return { open, value, openKey, setEl, start, cancel, confirm, markTyping, onInput, onKeydown }
}
