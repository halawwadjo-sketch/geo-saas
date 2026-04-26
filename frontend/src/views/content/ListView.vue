<template>
  <div class="space-y-4">
    <!-- 顶部状态 Tab + 生成按钮 -->
    <div class="flex items-center justify-between">
      <!-- 状态 Tab -->
      <div class="flex items-center gap-1 bg-surface-200 border border-border rounded-lg p-1">
        <button
          v-for="tab in tabs"
          :key="tab.value"
          @click="activeTab = tab.value"
          :class="[
            'text-xs font-medium px-3 py-1.5 rounded-md transition-colors',
            activeTab === tab.value
              ? 'bg-primary text-white shadow-glow-sm'
              : 'text-gray-400 hover:text-white',
          ]"
        >
          {{ tab.label }}
          <span
            v-if="tabCounts[tab.value] !== undefined"
            class="ml-1 opacity-60"
          >({{ tabCounts[tab.value] }})</span>
        </button>
      </div>

      <!-- 生成内容按钮 -->
      <Button variant="primary" size="sm" @click="showGenerateModal = true">
        <PlusIcon class="w-4 h-4" />
        生成内容
      </Button>
    </div>

    <!-- 加载中 -->
    <div v-if="loading" class="py-16 flex flex-col items-center gap-3 text-gray-500">
      <div class="w-8 h-8 border-2 border-primary border-t-transparent rounded-full animate-spin" />
      <span class="text-sm">加载内容列表…</span>
    </div>

    <!-- 错误 -->
    <div
      v-else-if="error"
      class="bg-red-500/10 border border-red-700 rounded-xl px-5 py-4 flex items-center gap-3 text-red-400 text-sm"
    >
      <AlertCircleIcon class="w-5 h-5 flex-shrink-0" />
      <span>{{ error }}</span>
      <button @click="loadContents" class="ml-auto underline text-xs">重试</button>
    </div>

    <!-- 内容表格 -->
    <div v-else class="bg-surface-50 border border-border rounded-xl overflow-hidden">
      <!-- 空态 -->
      <div
        v-if="filteredContents.length === 0"
        class="py-16 flex flex-col items-center gap-4 text-center"
      >
        <div class="w-14 h-14 rounded-2xl bg-surface-200 border border-border flex items-center justify-center">
          <FileTextIcon class="w-7 h-7 text-gray-600" />
        </div>
        <div>
          <p class="text-white font-medium mb-1">暂无内容</p>
          <p class="text-gray-500 text-sm">点击「生成内容」按钮，让 AI 为您创作优化内容</p>
        </div>
      </div>

      <div v-else class="overflow-x-auto">
        <table class="w-full">
          <thead>
            <tr class="border-b border-border">
              <th class="text-left px-5 py-3 text-xs font-medium text-gray-500 uppercase tracking-wider">平台 / 类型</th>
              <th class="text-left px-5 py-3 text-xs font-medium text-gray-500 uppercase tracking-wider">内容摘要</th>
              <th class="text-left px-5 py-3 text-xs font-medium text-gray-500 uppercase tracking-wider">引擎</th>
              <th class="text-left px-5 py-3 text-xs font-medium text-gray-500 uppercase tracking-wider">状态</th>
              <th class="text-left px-5 py-3 text-xs font-medium text-gray-500 uppercase tracking-wider">时间</th>
              <th class="text-right px-5 py-3 text-xs font-medium text-gray-500 uppercase tracking-wider">操作</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-border">
            <tr
              v-for="item in filteredContents"
              :key="item.id"
              class="hover:bg-surface-200/60 transition-colors"
            >
              <td class="px-5 py-3.5">
                <div>
                  <p class="text-sm text-white font-medium">{{ item.platform }}</p>
                  <p class="text-xs text-gray-500">{{ item.content_type }}</p>
                </div>
              </td>
              <td class="px-5 py-3.5 max-w-xs">
                <p
                  @click="openDetailDrawer(item)"
                  class="text-sm text-gray-300 truncate cursor-pointer hover:text-white transition-colors"
                  :title="item.content_text"
                >
                  {{ item.content_text.slice(0, 80) }}{{ item.content_text.length > 80 ? '…' : '' }}
                </p>
              </td>
              <td class="px-5 py-3.5">
                <span class="text-xs text-gray-400">{{ item.target_engine }}</span>
              </td>
              <td class="px-5 py-3.5">
                <Badge :variant="statusVariant(item.status)">{{ statusLabel(item.status) }}</Badge>
              </td>
              <td class="px-5 py-3.5 text-xs text-gray-500">{{ formatDate(item.created_at) }}</td>
              <td class="px-5 py-3.5">
                <div class="flex items-center justify-end gap-1">
                  <!-- 批准 -->
                  <button
                    v-if="canApprove(item.status)"
                    @click="changeStatus(item, 'approved')"
                    class="p-1.5 text-gray-500 hover:text-emerald-400 hover:bg-emerald-500/10 rounded-lg transition-colors"
                    title="批准"
                  >
                    <CheckCircleIcon class="w-4 h-4" />
                  </button>
                  <!-- 驳回 -->
                  <button
                    v-if="canReject(item.status)"
                    @click="changeStatus(item, 'rejected')"
                    class="p-1.5 text-gray-500 hover:text-red-400 hover:bg-red-500/10 rounded-lg transition-colors"
                    title="驳回"
                  >
                    <XCircleIcon class="w-4 h-4" />
                  </button>
                  <!-- 查看详情 -->
                  <button
                    @click="openDetailDrawer(item)"
                    class="p-1.5 text-gray-500 hover:text-white hover:bg-surface-300 rounded-lg transition-colors"
                    title="查看详情"
                  >
                    <EyeIcon class="w-4 h-4" />
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- 底部计数 -->
      <div v-if="filteredContents.length > 0" class="px-5 py-3 border-t border-border text-xs text-gray-600">
        共 {{ filteredContents.length }} 条内容
      </div>
    </div>

    <!-- 生成内容模态框 -->
    <Modal v-model="showGenerateModal" title="生成 AI 内容" size="sm">
      <form @submit.prevent="doGenerate" class="space-y-4">
        <!-- 目标平台 -->
        <div>
          <label class="block text-xs font-medium text-gray-400 mb-1.5">目标平台 <span class="text-red-400">*</span></label>
          <select
            v-model="generateForm.platform"
            required
            class="w-full bg-surface-200 border border-border text-white text-sm rounded-lg px-3 py-2.5 focus:outline-none focus:border-primary transition-colors"
          >
            <option value="">请选择平台…</option>
            <option value="dianping">大众点评</option>
            <option value="amap">高德地图</option>
            <option value="general">通用</option>
          </select>
        </div>

        <!-- 内容类型 -->
        <div>
          <label class="block text-xs font-medium text-gray-400 mb-1.5">内容类型 <span class="text-red-400">*</span></label>
          <select
            v-model="generateForm.content_type"
            required
            class="w-full bg-surface-200 border border-border text-white text-sm rounded-lg px-3 py-2.5 focus:outline-none focus:border-primary transition-colors"
          >
            <option value="">请选择类型…</option>
            <option value="title">标题</option>
            <option value="description">简介</option>
            <option value="long_post">长文</option>
          </select>
        </div>

        <!-- 目标引擎 -->
        <div>
          <label class="block text-xs font-medium text-gray-400 mb-1.5">目标 AI 引擎</label>
          <select
            v-model="generateForm.target_engine"
            class="w-full bg-surface-200 border border-border text-white text-sm rounded-lg px-3 py-2.5 focus:outline-none focus:border-primary transition-colors"
          >
            <option value="doubao">豆包</option>
            <option value="tongyi">通义</option>
          </select>
        </div>

        <!-- 生成数量 -->
        <div>
          <label class="block text-xs font-medium text-gray-400 mb-1.5">生成变体数量</label>
          <select
            v-model="generateForm.variant_count"
            class="w-full bg-surface-200 border border-border text-white text-sm rounded-lg px-3 py-2.5 focus:outline-none focus:border-primary transition-colors"
          >
            <option :value="1">1 个</option>
            <option :value="2">2 个</option>
            <option :value="3">3 个</option>
          </select>
        </div>
      </form>

      <template #footer>
        <Button variant="ghost" size="sm" @click="showGenerateModal = false" :disabled="generating">取消</Button>
        <Button variant="primary" size="sm" @click="doGenerate" :loading="generating">
          {{ generating ? 'AI 生成中…' : '开始生成' }}
        </Button>
      </template>
    </Modal>

    <!-- 内容详情抽屉 -->
    <Transition name="drawer">
      <div
        v-if="activeContent"
        class="fixed inset-0 z-40 flex justify-end"
        @mousedown.self="closeDetailDrawer"
      >
        <div class="absolute inset-0 bg-black/50 backdrop-blur-sm" @click="closeDetailDrawer" />
        <div class="relative z-10 w-full max-w-lg bg-surface-50 border-l border-border flex flex-col h-full overflow-y-auto">
          <!-- 抽屉头部 -->
          <div class="px-6 py-4 border-b border-border flex items-center justify-between flex-shrink-0">
            <div class="flex items-center gap-2">
              <Badge :variant="statusVariant(activeContent.status)">{{ statusLabel(activeContent.status) }}</Badge>
              <span class="text-sm text-gray-400">{{ activeContent.platform }} / {{ activeContent.content_type }}</span>
            </div>
            <button @click="closeDetailDrawer" class="text-gray-500 hover:text-white p-1.5 rounded-lg hover:bg-surface-300 transition-colors">
              <XIcon class="w-4 h-4" />
            </button>
          </div>

          <!-- 内容正文 -->
          <div class="px-6 py-5 flex-1 space-y-5">
            <div>
              <h4 class="text-xs font-medium text-gray-400 uppercase tracking-wider mb-3">内容正文</h4>
              <div class="bg-surface-200 rounded-xl p-4 text-sm text-gray-200 leading-relaxed whitespace-pre-wrap">
                {{ activeContent.content_text }}
              </div>
            </div>

            <!-- 质量检查 -->
            <div v-if="Object.keys(activeContent.quality_check).length > 0">
              <h4 class="text-xs font-medium text-gray-400 uppercase tracking-wider mb-3">质量检查</h4>
              <div class="bg-surface-200 rounded-xl p-4">
                <pre class="text-xs text-gray-400 overflow-x-auto">{{ JSON.stringify(activeContent.quality_check, null, 2) }}</pre>
              </div>
            </div>

            <!-- 元信息 -->
            <div class="grid grid-cols-2 gap-3 text-xs">
              <div class="bg-surface-200 rounded-lg p-3">
                <p class="text-gray-500 mb-1">目标引擎</p>
                <p class="text-gray-300 font-medium">{{ activeContent.target_engine }}</p>
              </div>
              <div class="bg-surface-200 rounded-lg p-3">
                <p class="text-gray-500 mb-1">变体序号</p>
                <p class="text-gray-300 font-medium">#{{ activeContent.variant_index + 1 }}</p>
              </div>
              <div class="bg-surface-200 rounded-lg p-3 col-span-2">
                <p class="text-gray-500 mb-1">创建时间</p>
                <p class="text-gray-300">{{ formatDate(activeContent.created_at) }}</p>
              </div>
            </div>

            <!-- 操作按钮 -->
            <div class="flex gap-2 pt-2">
              <Button
                v-if="canApprove(activeContent.status)"
                variant="primary"
                size="sm"
                @click="changeStatus(activeContent, 'approved')"
              >
                <CheckCircleIcon class="w-4 h-4" />
                批准
              </Button>
              <Button
                v-if="canReject(activeContent.status)"
                variant="danger"
                size="sm"
                @click="changeStatus(activeContent, 'rejected')"
              >
                <XCircleIcon class="w-4 h-4" />
                驳回
              </Button>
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
  FileText as FileTextIcon,
  CheckCircle as CheckCircleIcon,
  XCircle as XCircleIcon,
  Eye as EyeIcon,
  X as XIcon,
} from 'lucide-vue-next'
import { contentApi } from '@/api/content'
import { useToastStore } from '@/stores/toast'
import Badge from '@/components/ui/Badge.vue'
import Modal from '@/components/ui/Modal.vue'
import Button from '@/components/ui/Button.vue'
import type { ContentItem, ContentStatus } from '@/types'

const route = useRoute()
const toast = useToastStore()

const clientId = computed(() => route.params.clientId as string)

// ── Tab 配置 ──────────────────────────────────────────────────────────────────

const tabs = [
  { value: 'all', label: '全部' },
  { value: 'draft', label: '草稿' },
  { value: 'reviewing', label: '待审' },
  { value: 'approved', label: '已批准' },
  { value: 'rejected', label: '已驳回' },
]

const activeTab = ref('all')

// ── 列表状态 ─────────────────────────────────────────────────────────────────

const contents = ref<ContentItem[]>([])
const loading = ref(false)
const error = ref('')

const filteredContents = computed(() => {
  if (activeTab.value === 'all') return contents.value
  return contents.value.filter((c) => c.status === activeTab.value)
})

const tabCounts = computed(() => {
  const counts: Record<string, number> = { all: contents.value.length }
  for (const t of tabs) {
    if (t.value !== 'all') {
      counts[t.value] = contents.value.filter((c) => c.status === t.value).length
    }
  }
  return counts
})

async function loadContents() {
  if (!clientId.value) return
  loading.value = true
  error.value = ''
  try {
    const res = await contentApi.list(clientId.value)
    contents.value = res.data
  } catch {
    error.value = '加载内容列表失败，请稍后重试'
    toast.error('加载内容失败')
  } finally {
    loading.value = false
  }
}

onMounted(() => loadContents())
watch(clientId, () => loadContents())

// ── 格式化工具 ───────────────────────────────────────────────────────────────

function formatDate(iso: string) {
  if (!iso) return '—'
  return new Date(iso).toLocaleDateString('zh-CN', { year: 'numeric', month: '2-digit', day: '2-digit' })
}

function statusVariant(s: string): 'gray' | 'info' | 'success' | 'danger' | 'purple' {
  const map: Record<string, 'gray' | 'info' | 'success' | 'danger' | 'purple'> = {
    draft: 'gray',
    reviewing: 'info',
    approved: 'success',
    published: 'purple',
    rejected: 'danger',
  }
  return map[s] ?? 'gray'
}

function statusLabel(s: string) {
  const map: Record<string, string> = {
    draft: '草稿',
    reviewing: '待审',
    approved: '已批准',
    published: '已发布',
    rejected: '已驳回',
  }
  return map[s] ?? s
}

function canApprove(status: string) {
  return status === 'draft' || status === 'reviewing'
}

function canReject(status: string) {
  return status === 'draft' || status === 'reviewing' || status === 'approved'
}

// ── 状态修改 ──────────────────────────────────────────────────────────────────

async function changeStatus(item: ContentItem, newStatus: ContentStatus) {
  try {
    await contentApi.updateStatus(clientId.value, item.id, { status: newStatus })
    toast.success(`内容已${newStatus === 'approved' ? '批准' : '驳回'}`)
    await loadContents()
    // 同步更新抽屉中显示的数据
    if (activeContent.value?.id === item.id) {
      const updated = contents.value.find((c) => c.id === item.id)
      if (updated) activeContent.value = updated
    }
  } catch {
    toast.error('操作失败，请稍后重试')
  }
}

// ── 生成内容 ──────────────────────────────────────────────────────────────────

const showGenerateModal = ref(false)
const generating = ref(false)

const generateForm = ref({
  platform: '',
  content_type: '',
  target_engine: 'doubao',
  variant_count: 1,
})

async function doGenerate() {
  if (!generateForm.value.platform || !generateForm.value.content_type) {
    toast.warning('请选择平台和内容类型')
    return
  }
  generating.value = true
  try {
    await contentApi.generate(clientId.value, {
      platform: generateForm.value.platform,
      content_type: generateForm.value.content_type,
      target_engine: generateForm.value.target_engine,
      variant_count: generateForm.value.variant_count,
    })
    toast.success('内容生成成功')
    showGenerateModal.value = false
    generateForm.value = { platform: '', content_type: '', target_engine: 'doubao', variant_count: 1 }
    await loadContents()
  } catch {
    toast.error('内容生成失败，请检查 LLM 配置')
  } finally {
    generating.value = false
  }
}

// ── 详情抽屉 ─────────────────────────────────────────────────────────────────

const activeContent = ref<ContentItem | null>(null)

function openDetailDrawer(item: ContentItem) {
  activeContent.value = item
}

function closeDetailDrawer() {
  activeContent.value = null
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
