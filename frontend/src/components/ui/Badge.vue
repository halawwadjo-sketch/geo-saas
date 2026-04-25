<template>
  <span :class="['inline-flex items-center px-2 py-0.5 rounded-md text-xs font-semibold', variantClass]">
    <slot />
  </span>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    variant?: 'default' | 'success' | 'warning' | 'danger' | 'info' | 'purple' | 'gray'
  }>(),
  { variant: 'default' },
)

const variantClass = computed(() => {
  const map: Record<string, string> = {
    default: 'bg-surface-200 border border-border text-gray-300',
    success: 'bg-emerald-500/15 border border-emerald-700 text-emerald-400',
    warning: 'bg-amber-500/15 border border-amber-600 text-amber-400',
    danger:  'bg-red-500/15 border border-red-700 text-red-400',
    info:    'bg-blue-500/15 border border-blue-700 text-blue-400',
    purple:  'bg-purple-500/15 border border-purple-700 text-purple-400',
    gray:    'bg-gray-700/40 border border-gray-600 text-gray-400',
  }
  return map[props.variant]
})
</script>
