<template>
  <div :class="['bg-surface-50 border border-border rounded-xl', padded ? 'p-5' : '', $attrs.class]">
    <div v-if="title || $slots.header" class="flex items-center justify-between mb-4">
      <h3 v-if="title" class="text-sm font-semibold text-gray-300 uppercase tracking-wider">
        {{ title }}
      </h3>
      <slot name="header" />
    </div>
    <slot />
  </div>
</template>

<script setup lang="ts">
withDefaults(
  defineProps<{
    title?: string
    padded?: boolean
  }>(),
  { padded: true },
)
</script>
