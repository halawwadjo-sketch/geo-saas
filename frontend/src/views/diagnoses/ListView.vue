<template>
  <div class="space-y-4">
    <!-- 顶部 severity 多选筛选 -->
    <div class="flex flex-wrap gap-2 items-center">
      <span class="text-xs text-gray-500 font-medium uppercase tracking-wider">筛选：</span>
      <button
        v-for="sev in severities"
        :key="sev.value"
        @click="toggleSeverity(sev.value)"
        :class="[
          'flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors',
          selectedSeverities.has(sev.value)
            ? sev.activeClass
            : 'bg-surface-200 border-border text-gray-500 hover:text-gray-300',
        ]"
      >
        <span :class="['w-2 h-2 rounded-full', sev.dotColor]" />
        {{ sev.label }}
      </button>
      <button
        v-if="selectedSeverities.size > 0"
        @click="selectedSeverities.clear()"
        class="text-xs text-gray-500 hover:text-gray-300 px-2 py-1.5"
      >
        清除
      </button>
    </div>

    <!-- 加载中 -->
    <div v-if="loading" class="py-16 flex flex-col items-center gap-3 text-gray-500">
      <div class="w-8 h-8 border-2 border-primary border-t-transparent rounded-full animate-spin" />
      <span class="text-sm">加载诊断数据…</span>
    </div>

    <!-- 错误 -->
    <div
      v-else-if="error"
      class="bg-red-500/10 border border-red-700 rounded-xl px-5 py-4 flex items-center gap-3 text-red-400 text-sm"
    >
      <AlertCircleIcon class="w-5 h-5 flex-shrink-0" />
      <span>{{ error }}</span>
      <button @click="loadDiagnoses" class="ml-auto underline text-xs">重试</button>
    </div>

    <!-- 空态（恭喜） -->
    <div
      v-else-if="filteredIssues.length === 0 && issues.length === 0"
      class="py-16 flex flex-col items-center gap-4 text-center"
    >
      <div class="w-16 h-16 rounded-2xl bg-emerald-500/10 border border-emerald-700 flex items-center justify-center">
        <CheckCircleIcon class="w-8 h-8 text-emerald-400" />
      </div>
      <div>
        <p class="text-white font-semibold text-lg mb-1">恭喜，暂无诊断问题</p>
        <p class="text-gray-500 text-sm">您的 GEO 状态良好，继续保持！</p>
      </div>
    </div>

    <!-- 筛选后无结果 -->
    <div
      v-else-if="filteredIssues.length === 0"
      class="py-10 flex flex-col items-center gap-3 text-gray-500 text-sm"
    >
      <FilterIcon class="w-8 h-8 opacity-40" />
      <p>当前筛选条件无匹配结果</p>
    </div>

    <!-- 诊断卡片列表 -->
    <div v-else class="space-y-2">
      <div
        v-for="issue in filteredIssues"
        :key="issue.id"
        @click="openDrawer(issue)"
        class="bg-surface-50 border border-border rounded-xl p-4 cursor-pointer hover:border-primary/50 hover:bg-surface-200/40 transition-all group"
      >
        <div class="flex items-start gap-4">
          <!-- 严重级别指示条 -->
          <div :class="['w-1 rounded-full flex-shrink-0 self-stretch', severityBar(issue.severity)]" />

          <div class="flex-1 min-w-0">
            <div class="flex items-center gap-2 mb-1.5">
              <Badge :variant="severityVariant(issue.severity)">
                {{ severityLabel(issue.severity) }}
              </Badge>
              <span class="text-xs text-gray-500">{{ issue.dimension }}</span>
              <span class="text-xs text-gray-600 ml-auto">{{ formatDate(issue.created_at) }}</span>
            </div>
            <p class="text-sm text-white font-medium truncate mb-1">
              影响分数：{{ issue.impact_score.toFixed(1) }}
            </p>
            <p v-if="issue.fix_suggestion" class="text-xs text-gray-500 line-clamp-2">
              {{ issue.fix_suggestion }}
            </p>
          </div>

          <ChevronRightIcon
            class="w-4 h-4 text-gray-600 flex-shrink-0 group-hover:text-gray-300 transition-colors"
          />
        </div>
      </div>
    </div>

    <!-- 右侧详情抽屉 -->
    <Transition name="drawer">
      <div
        v-if="activeIssue"
        class="fixed inset-0 z-40 flex justify-end"
        @mousedown.self="closeDrawer"
      >
        <div class="absolute inset-0 bg-black/50 backdrop-blur-sm" @click="closeDrawer" />
        <div class="relative z-10 w-full max-w-md bg-surface-50 border-l border-border flex flex-col h-full overflow-y-auto">
          <!-- 抽屉头部 -->
          <div class="px-6 py-4 border-b border-border flex items-center justify-between flex-shrink-0">
            <div class="flex items-center gap-2">
              <Badge :variant="severityVariant(activeIssue.severity)">
                {{ severityLabel(activeIssue.severity) }}
              </Badge>
              <span class="text-sm font-medium text-white">{{ activeIssue.dimension }}</span>
            </div>
            <button
              @click="closeDrawer"
              class="text-gray-500 hover:text-white p-1.5 rounded-lg hover:bg-surface-300 transition-colors"
            >
              <XIcon class="w-4 h-4" />
            </button>
          </div>

          <!-- 抽屉内容 -->
          <div class="px-6 py-5 space-y-5 flex-1">
            <!-- 基本信息 -->
            <div class="grid grid-cols-2 gap-3">
              <div class="bg-surface-200 rounded-lg p-3">
                <p class="text-xs text-gray-500 mb-1">影响分数</p>
                <p class="text-lg font-bold text-white">{{ activeIssue.impact_score.toFixed(1) }}</p>
              </div>
              <div class="bg-surface-200 rounded-lg p-3">
                <p class="text-xs text-gray-500 mb-1">处理状态</p>
                <p class="text-sm font-medium text-gray-300">{{ statusLabel(activeIssue.status) }}</p>
              </div>
              <div v-if="activeIssue.fix_difficulty" class="bg-surface-200 rounded-lg p-3">
                <p class="text-xs text-gray-500 mb-1">修复难度</p>
                <p class="text-sm font-medium text-gray-300">{{ activeIssue.fix_difficulty }}</p>
              </div>
              <div v-if="activeIssue.expected_gain" class="bg-surface-200 rounded-lg p-3">
                <p class="text-xs text-gray-500 mb-1">预期收益</p>
                <p class="text-sm font-medium text-emerald-400">+{{ activeIssue.expected_gain.toFixed(1) }}</p>
              </div>
            </div>

            <!-- 修复建议 -->
            <div v-if="activeIssue.fix_suggestion">
              <h4 class="text-xs font-medium text-gray-400 uppercase tracking-wider mb-2">修复建议</h4>
              <div class="bg-surface-200 rounded-xl p-4 text-sm text-gray-300 leading-relaxed whitespace-pre-wrap">
                {{ activeIssue.fix_suggestion }}
              </div>
            </div>

            <!-- 创建时间 -->
            <div class="flex items-center gap-2 text-xs text-gray-600">
              <CalendarIcon class="w-3.5 h-3.5" />
              <span>发现时间：{{ formatDate(activeIssue.created_at) }}</span>
            </div>
          </div>
        </div>
      </div>
    </Transition>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import {
  AlertCircle as AlertCircleIcon,
  CheckCircle as CheckCircleIcon,
  ChevronRight as ChevronRightIcon,
  X as XIcon,
  Filter as FilterIcon,
  Calendar as CalendarIcon,
} from 'lucide-vue-next'
import { scoringApi } from '@/api/scoring'
import { useToastStore } from '@/stores/toast'
import Badge from '@/components/ui/Badge.vue'
import type { DiagnosticIssue } from '@/types'

const route = useRoute()
const toast = useToastStore()

const clientId = computed(() => route.params.clientId as string)

// ── 严重级别配置 ─────────────────────────────────────────────────────────────

type Severity = 'critical' | 'high' | 'medium' | 'low'

const severities = [
  {
    value: 'critical' as Severity,
    label: '严重',
    dotColor: 'bg-red-500',
    activeClass: 'bg-red-500/15 border-red-700 text-red-400',
  },
  {
    value: 'high' as Severity,
    label: '高',
    dotColor: 'bg-amber-500',
    activeClass: 'bg-amber-500/15 border-amber-600 text-amber-400',
  },
  {
    value: 'medium' as Severity,
    label: '中',
    dotColor: 'bg-yellow-400',
    activeClass: 'bg-yellow-400/10 border-yellow-600 text-yellow-400',
  },
  {
    value: 'low' as Severity,
    label: '低',
    dotColor: 'bg-gray-500',
    activeClass: 'bg-gray-700 border-gray-600 text-gray-300',
  },
]

const selectedSeverities = ref(new Set<Severity>())

function toggleSeverity(sev: Severity) {
  if (selectedSeverities.value.has(sev)) {
    selectedSeverities.value.delete(sev)
  } else {
    selectedSeverities.value.add(sev)
  }
  // 触发响应式更新
  selectedSeverities.value = new Set(selectedSeverities.value)
}

// ── 列表状态 ─────────────────────────────────────────────────────────────────

const issues = ref<DiagnosticIssue[]>([])
const loading = ref(false)
const error = ref('')

const filteredIssues = computed(() => {
  if (selectedSeverities.value.size === 0) return issues.value
  return issues.value.filter((i) => selectedSeverities.value.has(i.severity as Severity))
})

async function loadDiagnoses() {
  if (!clientId.value) return
  loading.value = true
  error.value = ''
  try {
    const res = await scoringApi.diagnoses(clientId.value)
    issues.value = res.data
  } catch {
    error.value = '加载诊断数据失败，请稍后重试'
    toast.error('加载诊断失败')
  } finally {
    loading.value = false
  }
}

onMounted(() => loadDiagnoses())
watch(clientId, () => loadDiagnoses())

// ── 格式化工具 ───────────────────────────────────────────────────────────────

function formatDate(iso: string) {
  if (!iso) return '—'
  return new Date(iso).toLocaleDateString('zh-CN', { year: 'numeric', month: '2-digit', day: '2-digit' })
}

function severityVariant(sev: string): 'danger' | 'warning' | 'gray' | 'info' {
  const map: Record<string, 'danger' | 'warning' | 'gray' | 'info'> = {
    critical: 'danger',
    high: 'warning',
    medium: 'info',
    low: 'gray',
  }
  return map[sev] ?? 'gray'
}

function severityLabel(sev: string) {
  const map: Record<string, string> = { critical: '严重', high: '高', medium: '中', low: '低' }
  return map[sev] ?? sev
}

function severityBar(sev: string) {
  const map: Record<string, string> = {
    critical: 'bg-red-500',
    high: 'bg-amber-500',
    medium: 'bg-yellow-400',
    low: 'bg-gray-600',
  }
  return map[sev] ?? 'bg-gray-600'
}

function statusLabel(status: string) {
  const map: Record<string, string> = {
    open: '待处理',
    in_progress: '处理中',
    resolved: '已解决',
    wont_fix: '不修复',
  }
  return map[status] ?? status
}

// ── 抽屉 ─────────────────────────────────────────────────────────────────────

const activeIssue = ref<DiagnosticIssue | null>(null)

function openDrawer(issue: DiagnosticIssue) {
  activeIssue.value = issue
}

function closeDrawer() {
  activeIssue.value = null
}
</script>

<style scoped>
.drawer-enter-active,
.drawer-leave-active {
  transition: opacity 0.2s ease;
}
.drawer-enter-from,
.drawer-leave-to {
  opacity: 0;
}
.line-clamp-2 {
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
</style>
