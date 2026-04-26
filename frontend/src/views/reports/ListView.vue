<template>
  <div class="space-y-5">
    <!-- 顶部操作栏 -->
    <div class="flex items-center justify-between">
      <p class="text-sm text-gray-400">共 {{ snapshots.length }} 份报告快照</p>
      <Button variant="primary" size="sm" @click="showGenerateModal = true">
        <PlusIcon class="w-4 h-4" />
        生成本周报告
      </Button>
    </div>

    <!-- 加载中 -->
    <div v-if="loading" class="py-16 flex flex-col items-center gap-3 text-gray-500">
      <div class="w-8 h-8 border-2 border-primary border-t-transparent rounded-full animate-spin" />
      <span class="text-sm">加载报告数据…</span>
    </div>

    <!-- 错误 -->
    <div
      v-else-if="error"
      class="bg-red-500/10 border border-red-700 rounded-xl px-5 py-4 flex items-center gap-3 text-red-400 text-sm"
    >
      <AlertCircleIcon class="w-5 h-5 flex-shrink-0" />
      <span>{{ error }}</span>
      <button @click="loadReports" class="ml-auto underline text-xs">重试</button>
    </div>

    <!-- 空态 -->
    <div
      v-else-if="snapshots.length === 0"
      class="py-16 flex flex-col items-center gap-4 text-center"
    >
      <div class="w-16 h-16 rounded-2xl bg-surface-200 border border-border flex items-center justify-center">
        <BarChart2Icon class="w-8 h-8 text-gray-600" />
      </div>
      <div>
        <p class="text-white font-medium mb-1">暂无报告快照</p>
        <p class="text-gray-500 text-sm">点击「生成本周报告」生成第一份周报</p>
      </div>
    </div>

    <!-- 快照卡片网格（时间倒序） -->
    <div v-else class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
      <div
        v-for="snap in snapshots"
        :key="snap.id"
        @click="openDrawer(snap)"
        class="bg-surface-50 border border-border rounded-xl p-5 cursor-pointer hover:border-primary/50 hover:bg-surface-200/40 transition-all group"
      >
        <!-- 卡片顶部 -->
        <div class="flex items-start justify-between mb-3">
          <div>
            <p class="text-base font-semibold text-white">{{ snap.label }}</p>
            <p class="text-xs text-gray-500 mt-0.5">
              {{ snap.period_start || '—' }} → {{ snap.period_end || '—' }}
            </p>
          </div>
          <div class="w-9 h-9 rounded-lg bg-primary/10 border border-primary/20 flex items-center justify-center flex-shrink-0">
            <FileBarChartIcon class="w-5 h-5 text-primary" />
          </div>
        </div>

        <!-- 关键指标行 -->
        <div class="grid grid-cols-3 gap-2 mb-4">
          <div
            v-for="metric in getMetrics(snap)"
            :key="metric.label"
            class="bg-surface-200 rounded-lg px-2 py-2 text-center"
          >
            <p class="text-lg font-bold text-white leading-none mb-0.5">
              {{ metric.value ?? '—' }}
            </p>
            <p class="text-xs text-gray-500">{{ metric.label }}</p>
          </div>
        </div>

        <!-- 底部 -->
        <div class="flex items-center justify-between">
          <p class="text-xs text-gray-600">{{ formatDate(snap.created_at) }}</p>
          <div class="flex items-center gap-2">
            <ChevronRightIcon class="w-4 h-4 text-gray-600 group-hover:text-gray-300 transition-colors" />
          </div>
        </div>
      </div>
    </div>

    <!-- 生成报告模态框 -->
    <Modal v-model="showGenerateModal" title="生成本周报告" size="sm">
      <div class="space-y-4">
        <p class="text-sm text-gray-400">系统将聚合本周数据并生成报告快照，通常需要几秒钟。</p>
        <div>
          <label class="block text-xs font-medium text-gray-400 mb-1.5">报告标签 <span class="text-red-400">*</span></label>
          <input
            v-model="generateLabel"
            type="text"
            :placeholder="defaultLabel"
            class="w-full bg-surface-200 border border-border text-white text-sm rounded-lg px-3 py-2.5 focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary/30 transition-colors"
          />
          <p class="text-xs text-gray-600 mt-1">如：2026-W17、2026-04-25 等</p>
        </div>
      </div>

      <template #footer>
        <Button variant="ghost" size="sm" @click="showGenerateModal = false" :disabled="generating">取消</Button>
        <Button variant="primary" size="sm" @click="doGenerate" :loading="generating">生成报告</Button>
      </template>
    </Modal>

    <!-- 快照详情抽屉 -->
    <Transition name="drawer">
      <div
        v-if="activeSnapshot"
        class="fixed inset-0 z-40 flex justify-end"
        @mousedown.self="closeDrawer"
      >
        <div class="absolute inset-0 bg-black/50 backdrop-blur-sm" @click="closeDrawer" />
        <div class="relative z-10 w-full max-w-lg bg-surface-50 border-l border-border flex flex-col h-full overflow-y-auto">
          <!-- 头部 -->
          <div class="px-6 py-4 border-b border-border flex items-center justify-between flex-shrink-0">
            <div>
              <p class="text-base font-semibold text-white">{{ activeSnapshot.label }}</p>
              <p class="text-xs text-gray-500">
                {{ activeSnapshot.period_start }} — {{ activeSnapshot.period_end }}
              </p>
            </div>
            <button @click="closeDrawer" class="text-gray-500 hover:text-white p-1.5 rounded-lg hover:bg-surface-300 transition-colors">
              <XIcon class="w-4 h-4" />
            </button>
          </div>

          <!-- 内容 -->
          <div class="px-6 py-5 flex-1 space-y-5">
            <!-- 关键指标 -->
            <div>
              <h4 class="text-xs font-medium text-gray-400 uppercase tracking-wider mb-3">关键指标</h4>
              <div class="grid grid-cols-3 gap-3">
                <div
                  v-for="metric in getMetrics(activeSnapshot)"
                  :key="metric.label"
                  class="bg-surface-200 rounded-xl p-3 text-center"
                >
                  <p class="text-2xl font-bold text-white mb-1">{{ metric.value ?? '—' }}</p>
                  <p class="text-xs text-gray-500">{{ metric.label }}</p>
                </div>
              </div>
            </div>

            <!-- 完整 snapshot_data -->
            <div v-if="activeSnapshotDetail">
              <h4 class="text-xs font-medium text-gray-400 uppercase tracking-wider mb-3">完整快照数据</h4>
              <div class="bg-surface-200 rounded-xl p-4 overflow-x-auto">
                <pre class="text-xs text-gray-400 whitespace-pre-wrap break-all">{{ JSON.stringify(activeSnapshotDetail.snapshot_data, null, 2) }}</pre>
              </div>
            </div>
            <div v-else-if="loadingDetail" class="flex items-center gap-2 text-gray-500 text-sm">
              <div class="w-4 h-4 border-2 border-primary border-t-transparent rounded-full animate-spin" />
              <span>加载详情…</span>
            </div>

            <!-- 创建时间 -->
            <div class="text-xs text-gray-600">
              生成时间：{{ formatDate(activeSnapshot.created_at) }}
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
  Plus as PlusIcon,
  AlertCircle as AlertCircleIcon,
  BarChart2 as BarChart2Icon,
  ChevronRight as ChevronRightIcon,
  FileBarChart as FileBarChartIcon,
  X as XIcon,
} from 'lucide-vue-next'
import { reportsApi } from '@/api/reports'
import { useToastStore } from '@/stores/toast'
import Modal from '@/components/ui/Modal.vue'
import Button from '@/components/ui/Button.vue'
import type { ReportSnapshot, ReportSnapshotDetail } from '@/types'

const route = useRoute()
const toast = useToastStore()

const clientId = computed(() => route.params.clientId as string)

// ── 列表状态 ─────────────────────────────────────────────────────────────────

const snapshots = ref<ReportSnapshot[]>([])
const loading = ref(false)
const error = ref('')

async function loadReports() {
  if (!clientId.value) return
  loading.value = true
  error.value = ''
  try {
    const res = await reportsApi.list(clientId.value)
    snapshots.value = res.data
  } catch {
    error.value = '加载报告列表失败，请稍后重试'
    toast.error('加载报告失败')
  } finally {
    loading.value = false
  }
}

onMounted(() => loadReports())
watch(clientId, () => loadReports())

// ── 格式化工具 ───────────────────────────────────────────────────────────────

function formatDate(iso: string) {
  if (!iso) return '—'
  return new Date(iso).toLocaleDateString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  })
}

/** 从 snapshot_data 提取关键指标（仅用于列表卡片显示） */
function getMetrics(snap: ReportSnapshot): Array<{ label: string; value: string | null }> {
  const detail = activeSnapshot.value?.id === snap.id ? activeSnapshotDetail.value : null
  const data = detail?.snapshot_data ?? {}
  const summary = (data.summary as Record<string, number> | undefined) ?? {}
  const scores = (data.scores as Array<Record<string, number>> | undefined) ?? []

  // 尝试从 scores 数组中取最新评分的 total_score
  const totalScore = scores.length > 0 ? scores[0]?.total_score ?? null : null

  return [
    {
      label: '总分',
      value: totalScore !== null ? (totalScore as number).toFixed(1) : null,
    },
    {
      label: '可见度',
      value: summary.avg_visibility !== undefined ? (summary.avg_visibility as number).toFixed(1) : null,
    },
    {
      label: '诊断数',
      value: summary.issue_count !== undefined ? String(summary.issue_count) : null,
    },
  ]
}

// ── 生成报告 ──────────────────────────────────────────────────────────────────

const showGenerateModal = ref(false)
const generating = ref(false)
const generateLabel = ref('')

/** 默认标签：本周的 ISO 周号 */
const defaultLabel = computed(() => {
  const now = new Date()
  const year = now.getFullYear()
  const start = new Date(year, 0, 1)
  const week = Math.ceil(((now.getTime() - start.getTime()) / 86400000 + start.getDay() + 1) / 7)
  return `${year}-W${String(week).padStart(2, '0')}`
})

async function doGenerate() {
  const label = generateLabel.value.trim() || defaultLabel.value
  generating.value = true
  try {
    await reportsApi.generate(clientId.value, { label })
    toast.success(`报告「${label}」生成成功`)
    showGenerateModal.value = false
    generateLabel.value = ''
    await loadReports()
  } catch {
    toast.error('生成报告失败，请稍后重试')
  } finally {
    generating.value = false
  }
}

// ── 详情抽屉 ─────────────────────────────────────────────────────────────────

const activeSnapshot = ref<ReportSnapshot | null>(null)
const activeSnapshotDetail = ref<ReportSnapshotDetail | null>(null)
const loadingDetail = ref(false)

async function openDrawer(snap: ReportSnapshot) {
  activeSnapshot.value = snap
  activeSnapshotDetail.value = null
  loadingDetail.value = true
  try {
    const res = await reportsApi.get(clientId.value, snap.id)
    activeSnapshotDetail.value = res.data
  } catch {
    toast.error('加载快照详情失败')
  } finally {
    loadingDetail.value = false
  }
}

function closeDrawer() {
  activeSnapshot.value = null
  activeSnapshotDetail.value = null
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
</style>
