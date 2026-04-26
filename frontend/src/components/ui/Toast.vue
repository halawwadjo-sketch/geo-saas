<template>
  <!-- 右下角固定定位的 Toast 容器 -->
  <Teleport to="body">
    <div class="fixed bottom-6 right-6 z-50 flex flex-col gap-2 pointer-events-none">
      <TransitionGroup name="toast">
        <div
          v-for="toast in toastStore.toasts"
          :key="toast.id"
          :class="[
            'flex items-center gap-3 px-4 py-3 rounded-xl border text-sm font-medium shadow-lg pointer-events-auto max-w-sm',
            typeClass[toast.type],
          ]"
        >
          <component :is="typeIcon[toast.type]" class="w-4 h-4 flex-shrink-0" />
          <span class="flex-1">{{ toast.message }}</span>
          <button
            @click="toastStore.remove(toast.id)"
            class="opacity-60 hover:opacity-100 transition-opacity"
          >
            <XIcon class="w-4 h-4" />
          </button>
        </div>
      </TransitionGroup>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { CheckCircle, Info, AlertTriangle, XCircle, X as XIcon } from 'lucide-vue-next'
import { useToastStore } from '@/stores/toast'

const toastStore = useToastStore()

const typeClass: Record<string, string> = {
  success: 'bg-emerald-950/90 border-emerald-700 text-emerald-300',
  error:   'bg-red-950/90 border-red-700 text-red-300',
  warning: 'bg-amber-950/90 border-amber-700 text-amber-300',
  info:    'bg-surface-50 border-border text-gray-200',
}

const typeIcon: Record<string, unknown> = {
  success: CheckCircle,
  error:   XCircle,
  warning: AlertTriangle,
  info:    Info,
}
</script>

<style scoped>
.toast-enter-active,
.toast-leave-active {
  transition: all 0.25s ease;
}
.toast-enter-from {
  opacity: 0;
  transform: translateX(24px);
}
.toast-leave-to {
  opacity: 0;
  transform: translateX(24px);
}
</style>
