/**
 * Toast 全局通知 Store
 * 通过 useToastStore().show() 在任意组件中触发通知
 */
import { defineStore } from 'pinia'
import { ref } from 'vue'

export type ToastType = 'success' | 'error' | 'info' | 'warning'

export interface ToastItem {
  id: number
  type: ToastType
  message: string
  duration: number
}

let _id = 0

export const useToastStore = defineStore('toast', () => {
  const toasts = ref<ToastItem[]>([])

  function show(message: string, type: ToastType = 'info', duration = 3000) {
    const id = ++_id
    toasts.value.push({ id, type, message, duration })
    setTimeout(() => remove(id), duration)
  }

  function remove(id: number) {
    const idx = toasts.value.findIndex((t) => t.id === id)
    if (idx !== -1) toasts.value.splice(idx, 1)
  }

  /** 快捷方法 */
  const success = (msg: string) => show(msg, 'success')
  const error = (msg: string) => show(msg, 'error', 4000)
  const info = (msg: string) => show(msg, 'info')
  const warning = (msg: string) => show(msg, 'warning')

  return { toasts, show, remove, success, error, info, warning }
})
