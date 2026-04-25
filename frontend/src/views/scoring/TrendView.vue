<template>
  <div class="space-y-5">
    <!-- 顶部操作栏 -->
    <div class="flex items-center justify-between">
      <!-- 时间范围切换 -->
      <div class="flex items-center gap-1 bg-surface-200 border border-border rounded-lg p-1">
        <button
          v-for="d in [7, 30, 90]"
          :key="d"
          @click="days = d"
          :class="[
            'text-xs font-medium px-3 py-1.5 rounded-md transition-colors',
            days === d ? 'bg-primary text-white shadow-glow-sm' : 'text-gray-400 hover:text-white',
          ]"
        >
          {{ d }} 天
        </button>
      </div>

      <!-- 重算按钮 -->
      <Button
        variant="outline"
        size="sm"
        @click="triggerRecompute"
        :loading="recomputing"
        :disabled="recomputing"
      >
        <RefreshCwIcon class="w-4 h-4" />
        立即重算
      </Button>
    </div>

    <!-- 三维评分卡片 -->
    <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
      <!-- 骨架屏 -->
      <template v-if="loadingLatest">
        <div
          v-for="i in 3"
          :key="i"
          class="bg-surface-50 border border-border rounded-xl p-5 animate-pulse"
        >
          <div class="h-3 bg-surface-300 rounded w-1/2 mb-3" />
          <div class="h-8 bg-surface-300 rounded w-3/4 mb-2" />
          <div class="h-3 bg-surface-300 rounded w-1/3" />
        </div>
      </template>

      <template v-else>
        <div
          v-for="dim in dimensionCards"
          :key="dim.key"
          class="bg-surface-50 border border-border rounded-xl p-5"
        >
          <div class="flex items-center gap-2 mb-3">
            <component :is="dim.icon" class="w-4 h-4" :class="dim.color" />
            <p class="text-xs font-medium text-gray-400 uppercase tracking-wider">{{ dim.label }}</p>
          </div>
          <p class="text-3xl font-bold text-white mb-2">
            {{ dim.score !== null ? dim.score.toFixed(1) : '—' }}
          </p>
          <!-- 变化指示器 -->
          <div v-if="dim.change !== null" class="flex items-center gap-1">
            <TrendingUpIcon v-if="dim.change >= 0" class="w-4 h-4 text-emerald-400" />
            <TrendingDownIcon v-else class="w-4 h-4 text-red-400" />
            <span :class="dim.change >= 0 ? 'text-emerald-400' : 'text-red-400'" class="text-xs font-semibold">
              {{ dim.change >= 0 ? '+' : '' }}{{ dim.change.toFixed(1) }} vs 上期
            </span>
          </div>
          <p v-else class="text-xs text-gray-600">暂无对比数据</p>
        </div>
      </template>
    </div>

    <!-- 折线图 -->
    <div class="bg-surface-50 border border-border rounded-xl p-5">
      <div class="flex items-center justify-between mb-4">
        <h3 class="text-sm font-semibold text-gray-300 uppercase tracking-wider">
          评分趋势（最近 {{ days }} 天）
        </h3>
        <div class="flex items-center gap-4 text-xs">
          <div class="flex items-center gap-1.5">
            <span class="w-4 h-0.5 bg-blue-400 inline-block rounded" />
            <span class="text-gray-500">可见度</span>
          </div>
          <div class="flex items-center gap-1.5">
            <span class="w-4 h-0.5 bg-emerald-400 inline-block rounded" />
            <span class="text-gray-500">品牌提及率</span>
          </div>
          <div class="flex items-center gap-1.5">
            <span class="w-4 h-0.5 bg-amber-400 inline-block rounded" />
            <span class="text-gray-500">竞品差距</span>
          </div>
        </div>
      </div>

      <!-- 图表加载中 -->
      <div v-if="loadingHistory" class="h-64 flex items-center justify-center">
        <div class="w-8 h-8 border-2 border-primary border-t-transparent rounded-full animate-spin" />
      </div>

      <!-- 无数据 -->
      <div
        v-else-if="chartData.dates.length === 0"
        class="h-64 flex flex-col items-center justify-center gap-3 text-gray-500"
      >
        <BarChart2Icon class="w-10 h-10 opacity-40" />
        <p class="text-sm">暂无趋势数据，触发重算后将显示图表</p>
      </div>

      <!-- ECharts 折线图 -->
      <v-chart
        v-else
        :option="chartOption"
        :autoresize="true"
        class="h-64"
      />
    </div>

    <!-- 错误提示 -->
    <div
      v-if="error"
      class="bg-red-500/10 border border-red-700 rounded-xl px-5 py-4 flex items-center gap-3 text-red-400 text-sm"
    >
      <AlertCircleIcon class="w-5 h-5 flex-shrink-0" />
      <span>{{ error }}</span>
      <button @click="loadAll" class="ml-auto text-red-300 hover:text-red-100 underline text-xs">重试</button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import {
  RefreshCw as RefreshCwIcon,
  TrendingUp as TrendingUpIcon,
  TrendingDown as TrendingDownIcon,
  Eye,
  Megaphone,
  Swords,
  AlertCircle as AlertCircleIcon,
  BarChart2 as BarChart2Icon,
} from 'lucide-vue-next'
import VChart from 'vue-echarts'
import { use } from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { LineChart } from 'echarts/charts'
import { GridComponent, TooltipComponent } from 'echarts/components'
import { scoringApi } from '@/api/scoring'
import { useToastStore } from '@/stores/toast'
import Button from '@/components/ui/Button.vue'
import type { ScoreRecord } from '@/types'

// 按需注册 ECharts 组件（不含 Legend，用自定义图例）
use([CanvasRenderer, LineChart, GridComponent, TooltipComponent])

const route = useRoute()
const toast = useToastStore()

const clientId = computed(() => route.params.clientId as string)

// ── 状态 ─────────────────────────────────────────────────────────────────────

const days = ref(30)
const latestScores = ref<ScoreRecord[]>([])
const historyScores = ref<ScoreRecord[]>([])
const loadingLatest = ref(false)
const loadingHistory = ref(false)
const recomputing = ref(false)
const error = ref('')

// ── 数据加载 ─────────────────────────────────────────────────────────────────

async function loadLatest() {
  if (!clientId.value) return
  loadingLatest.value = true
  try {
    const res = await scoringApi.latest(clientId.value)
    latestScores.value = res.data
  } catch {
    error.value = '加载最新评分失败'
  } finally {
    loadingLatest.value = false
  }
}

async function loadHistory() {
  if (!clientId.value) return
  loadingHistory.value = true
  try {
    const res = await scoringApi.history(clientId.value, days.value)
    historyScores.value = res.data
  } catch {
    error.value = '加载历史数据失败'
  } finally {
    loadingHistory.value = false
  }
}

async function loadAll() {
  error.value = ''
  await Promise.all([loadLatest(), loadHistory()])
}

async function triggerRecompute() {
  if (!clientId.value) return
  recomputing.value = true
  try {
    await scoringApi.recompute(clientId.value)
    toast.success('已触发重新计算，约 30 秒后自动刷新')
    setTimeout(() => loadAll(), 30000)
  } catch {
    toast.error('触发重算失败，请稍后重试')
  } finally {
    recomputing.value = false
  }
}

onMounted(() => loadAll())
watch(days, () => loadHistory())
watch(clientId, () => loadAll())

// ── 维度卡片计算 ─────────────────────────────────────────────────────────────

function getDimScore(scores: ScoreRecord[], dim: string): number | null {
  if (scores.length === 0) return null
  const vals: number[] = []
  for (const s of scores) {
    const v = (s.dimension_scores ?? {})[dim]
    if (typeof v === 'number') vals.push(v)
  }
  if (vals.length === 0) {
    // fallback：用 total_score 均值
    return scores.reduce((sum, s) => sum + s.total_score, 0) / scores.length
  }
  return vals.reduce((a, b) => a + b, 0) / vals.length
}

function getDimChange(history: ScoreRecord[], dim: string): number | null {
  if (history.length < 2) return null
  // 历史倒序，[0]=最新，[1]=上一条
  const latest = (history[0].dimension_scores ?? {})[dim]
  const prev = (history[1].dimension_scores ?? {})[dim]
  if (typeof latest !== 'number' || typeof prev !== 'number') return null
  return latest - prev
}

const dimensionCards = computed(() => [
  {
    key: 'visibility',
    label: '可见度',
    icon: Eye,
    color: 'text-blue-400',
    score: getDimScore(latestScores.value, 'visibility'),
    change: getDimChange(historyScores.value, 'visibility'),
  },
  {
    key: 'mention_rate',
    label: '品牌提及率',
    icon: Megaphone,
    color: 'text-emerald-400',
    score: getDimScore(latestScores.value, 'mention_rate'),
    change: getDimChange(historyScores.value, 'mention_rate'),
  },
  {
    key: 'competitor_gap',
    label: '竞品差距',
    icon: Swords,
    color: 'text-amber-400',
    score: getDimScore(latestScores.value, 'competitor_gap'),
    change: getDimChange(historyScores.value, 'competitor_gap'),
  },
])

// ── 图表数据聚合 ─────────────────────────────────────────────────────────────

const chartData = computed(() => {
  const byDate = new Map<
    string,
    { visibility: number[]; mention_rate: number[]; competitor_gap: number[] }
  >()

  for (const s of historyScores.value) {
    const date = s.created_at.slice(0, 10)
    if (!byDate.has(date)) {
      byDate.set(date, { visibility: [], mention_rate: [], competitor_gap: [] })
    }
    const entry = byDate.get(date)!
    const dims = s.dimension_scores ?? {}

    if (typeof dims.visibility === 'number') entry.visibility.push(dims.visibility)
    if (typeof dims.mention_rate === 'number') entry.mention_rate.push(dims.mention_rate)
    if (typeof dims.competitor_gap === 'number') entry.competitor_gap.push(dims.competitor_gap)

    // fallback：dimension_scores 为空时，用 total_score 替代所有维度
    if (
      typeof dims.visibility !== 'number' &&
      typeof dims.mention_rate !== 'number' &&
      typeof dims.competitor_gap !== 'number'
    ) {
      entry.visibility.push(s.total_score)
      entry.mention_rate.push(s.total_score)
      entry.competitor_gap.push(s.total_score)
    }
  }

  const sortedDates = Array.from(byDate.keys()).sort()
  const avg = (arr: number[]) =>
    arr.length ? parseFloat((arr.reduce((a, b) => a + b, 0) / arr.length).toFixed(2)) : 0

  return {
    dates: sortedDates,
    visibility: sortedDates.map((d) => avg(byDate.get(d)!.visibility)),
    mention_rate: sortedDates.map((d) => avg(byDate.get(d)!.mention_rate)),
    competitor_gap: sortedDates.map((d) => avg(byDate.get(d)!.competitor_gap)),
  }
})

const chartOption = computed(() => ({
  backgroundColor: 'transparent',
  grid: { left: 44, right: 16, top: 12, bottom: 36, containLabel: false },
  tooltip: {
    trigger: 'axis' as const,
    backgroundColor: '#1e2130',
    borderColor: '#2a2f45',
    textStyle: { color: '#d1d5db', fontSize: 12 },
    formatter: (params: unknown[]) => {
      const items = params as Array<{ seriesName: string; value: number; marker: string }>
      const date = (params as Array<{ axisValue: string }>)[0]?.axisValue ?? ''
      return `<div style="font-size:12px;color:#9ca3af;margin-bottom:4px">${date}</div>` +
        items.map((p) => `<div>${p.marker} ${p.seriesName}：<b style="color:#fff">${p.value}</b></div>`).join('')
    },
  },
  xAxis: {
    type: 'category' as const,
    data: chartData.value.dates,
    axisLine: { lineStyle: { color: '#2a2f45' } },
    axisTick: { show: false },
    axisLabel: { color: '#6b7280', fontSize: 11 },
    splitLine: { show: false },
  },
  yAxis: {
    type: 'value' as const,
    min: 0,
    max: 100,
    axisLine: { show: false },
    axisTick: { show: false },
    axisLabel: { color: '#6b7280', fontSize: 11 },
    splitLine: { lineStyle: { color: '#2a2f45', type: 'dashed' as const } },
  },
  series: [
    {
      name: '可见度',
      type: 'line' as const,
      data: chartData.value.visibility,
      smooth: true,
      symbol: 'circle',
      symbolSize: 5,
      lineStyle: { color: '#60a5fa', width: 2 },
      itemStyle: { color: '#60a5fa' },
      areaStyle: { color: 'rgba(96,165,250,0.08)' },
    },
    {
      name: '品牌提及率',
      type: 'line' as const,
      data: chartData.value.mention_rate,
      smooth: true,
      symbol: 'circle',
      symbolSize: 5,
      lineStyle: { color: '#34d399', width: 2 },
      itemStyle: { color: '#34d399' },
      areaStyle: { color: 'rgba(52,211,153,0.08)' },
    },
    {
      name: '竞品差距',
      type: 'line' as const,
      data: chartData.value.competitor_gap,
      smooth: true,
      symbol: 'circle',
      symbolSize: 5,
      lineStyle: { color: '#fbbf24', width: 2 },
      itemStyle: { color: '#fbbf24' },
      areaStyle: { color: 'rgba(251,191,36,0.08)' },
    },
  ],
}))
</script>
