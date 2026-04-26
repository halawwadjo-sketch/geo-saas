<template>
  <Teleport to="body">
    <Transition name="modal">
      <div
        v-if="modelValue"
        class="fixed inset-0 z-40 flex items-center justify-center p-4"
        @mousedown.self="onBackdropClick"
      >
        <!-- 背景遮罩 -->
        <div class="absolute inset-0 bg-black/60 backdrop-blur-sm" />

        <!-- 模态框主体 -->
        <div
          class="relative z-10 w-full bg-surface-50 border border-border rounded-2xl shadow-2xl flex flex-col"
          :style="{ maxWidth: widthMap[size] }"
        >
          <!-- 标题栏 -->
          <div class="flex items-center justify-between px-6 py-4 border-b border-border">
            <h3 class="text-base font-semibold text-white">{{ title }}</h3>
            <button
              @click="$emit('update:modelValue', false)"
              class="text-gray-500 hover:text-white p-1.5 rounded-lg hover:bg-surface-300 transition-colors"
            >
              <XIcon class="w-4 h-4" />
            </button>
          </div>

          <!-- 内容区 -->
          <div class="px-6 py-5 flex-1 overflow-y-auto">
            <slot />
          </div>

          <!-- 底部操作区（可选） -->
          <div v-if="$slots.footer" class="px-6 py-4 border-t border-border flex justify-end gap-3">
            <slot name="footer" />
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup lang="ts">
import { X as XIcon } from 'lucide-vue-next'

const props = withDefaults(
  defineProps<{
    modelValue: boolean
    title?: string
    size?: 'sm' | 'md' | 'lg'
    closeOnBackdrop?: boolean
  }>(),
  {
    title: '',
    size: 'md',
    closeOnBackdrop: true,
  },
)

const emit = defineEmits<{
  'update:modelValue': [val: boolean]
}>()

const widthMap: Record<string, string> = {
  sm: '420px',
  md: '560px',
  lg: '720px',
}

function onBackdropClick() {
  if (props.closeOnBackdrop) emit('update:modelValue', false)
}
</script>

<style scoped>
.modal-enter-active,
.modal-leave-active {
  transition: opacity 0.2s ease;
}
.modal-enter-from,
.modal-leave-to {
  opacity: 0;
}
</style>
