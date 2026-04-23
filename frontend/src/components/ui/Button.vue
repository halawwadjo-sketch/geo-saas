<template>
  <button
    v-bind="$attrs"
    :disabled="disabled || loading"
    :class="buttonClass"
    @click="$emit('click', $event)"
  >
    <span v-if="loading" class="inline-flex items-center gap-2">
      <svg class="animate-spin w-4 h-4" viewBox="0 0 24 24" fill="none">
        <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4" />
        <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z" />
      </svg>
      <slot />
    </span>
    <slot v-else />
  </button>
</template>

<script setup lang="ts">
import { computed } from 'vue'

defineEmits<{ click: [e: MouseEvent] }>()

const props = withDefaults(
  defineProps<{
    variant?: 'primary' | 'secondary' | 'ghost' | 'danger' | 'outline'
    size?: 'sm' | 'md' | 'lg'
    loading?: boolean
    disabled?: boolean
  }>(),
  {
    variant: 'primary',
    size: 'md',
    loading: false,
    disabled: false,
  },
)

const variantClass: Record<string, string> = {
  primary:
    'bg-primary hover:bg-primary-700 text-white shadow-glow-sm hover:shadow-glow focus:ring-primary/50',
  secondary:
    'bg-surface-300 hover:bg-surface-400 text-white border border-border focus:ring-gray-500/50',
  ghost: 'bg-transparent hover:bg-surface-300 text-gray-300 hover:text-white focus:ring-gray-500/50',
  danger: 'bg-red-600 hover:bg-red-700 text-white focus:ring-red-500/50',
  outline:
    'bg-transparent border border-primary text-primary hover:bg-primary/10 focus:ring-primary/50',
}

const sizeClass: Record<string, string> = {
  sm: 'text-xs px-3 py-1.5 rounded-md gap-1.5',
  md: 'text-sm px-4 py-2 rounded-lg gap-2',
  lg: 'text-base px-5 py-2.5 rounded-xl gap-2',
}

const buttonClass = computed(() => [
  'inline-flex items-center justify-center font-medium transition-all duration-150 focus:outline-none focus:ring-2 disabled:opacity-50 disabled:cursor-not-allowed',
  variantClass[props.variant],
  sizeClass[props.size],
])
</script>
