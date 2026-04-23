<template>
  <RouterLink
    :to="to"
    class="flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm transition-all duration-150 group"
    :class="[
      isActive
        ? 'bg-primary/15 text-primary font-medium border border-primary/20'
        : 'text-gray-400 hover:text-white hover:bg-surface-300',
    ]"
  >
    <component
      :is="iconComponent"
      class="w-4 h-4 flex-shrink-0 transition-colors"
      :class="isActive ? 'text-primary' : 'text-gray-500 group-hover:text-gray-300'"
    />
    <slot />
  </RouterLink>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, RouterLink } from 'vue-router'
import {
  LayoutDashboard,
  Tags,
  TrendingUp,
  Stethoscope,
  FileText,
  BarChart2,
  Cpu,
  type LucideComponent,
} from 'lucide-vue-next'

const props = defineProps<{
  to: string
  icon: string
}>()

const route = useRoute()
const isActive = computed(() => route.path === props.to || route.path.startsWith(props.to + '/'))

const iconMap: Record<string, LucideComponent> = {
  'layout-dashboard': LayoutDashboard,
  tags: Tags,
  'trending-up': TrendingUp,
  stethoscope: Stethoscope,
  'file-text': FileText,
  'bar-chart-2': BarChart2,
  cpu: Cpu,
}

const iconComponent = computed(() => iconMap[props.icon] ?? FileText)
</script>
