<template>
  <div class="space-y-4">
    <!-- 顶部筛选栏 + 操作按钮 -->
    <div class="flex flex-col sm:flex-row gap-3 items-start sm:items-center justify-between">
      <!-- 筛选区 -->
      <div class="flex flex-wrap gap-2">
        <!-- 意图层级筛选 -->
        <select
          v-model="filterTier"
          class="bg-surface-200 border border-border text-gray-300 text-sm rounded-lg px-3 py-2 focus:outline-none focus:border-primary transition-colors"
        >
          <option value="">全部层级</option>
          <option value="T1">T1 — 高意图</option>
          <option value="T2">T2 — 中意图</option>
          <option value="T3">T3 — 低意图</option>
        </select>

        <!-- 状态筛选 -->
        <select
          v-model="filterStatus"
          class="bg-surface-200 border border-border text-gray-300 text-sm rounded-lg px-3 py-2 focus:outline-none focus:border-primary transition-colors"
        >
          <option value="">全部状态</option>
          <option value="active">活跃</option>
          <option value="paused">暂停</option>
          <option value="archived">归档</option>
        </select>

        <!-- 关键词搜索 -->
        <div class="relative">
          <SearchIcon class="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-500 pointer-events-none" />
          <input
            v-model="searchText"
            type="text"
            placeholder="搜索关键词…"
            class="bg-surface-200 border border-border text-gray-300 text-sm rounded-lg pl-9 pr-3 py-2 focus:outline-none focus:border-primary transition-colors w-48"
          />
        </div>
      </div>

      <!-- 新建按钮 -->
      <Button @click="openCreateModal" variant="primary" size="sm">
        <PlusIcon class="w-4 h-4" />
        新建关键词
      </Button>
    </div>

    <!-- 数据表格 -->
    <div class="bg-surface-50 border border-border rounded-xl overflow-hidden">
      <!-- 加载中 -->
      <div v-if="loading" class="py-16 flex flex-col items-center gap-3 text-gray-500">
        <div class="w-8 h-8 border-2 border-primary border-t-transparent rounded-full animate-spin" />
        <span class="text-sm">加载中…</span>
      </div>

      <!-- 错误 -->
      <div v-else-if="error" class="py-12 flex flex-col items-center gap-3 text-red-400 text-sm">
        <AlertCircleIcon class="w-10 h-10 opacity-50" />
        <p>{{ error }}</p>
        <Button @click="loadKeywords" variant="outline" size="sm">重试</Button>
      </div>

      <!-- 空态 -->
      <div v-else-if="filteredKeywords.length === 0" class="py-16 flex flex-col items-center gap-4 text-center">
        <div class="w-16 h-16 rounded-2xl bg-surface-200 border border-border flex items-center justify-center">
          <TagsIcon class="w-8 h-8 text-gray-600" />
        </div>
        <div>
          <p class="text-white font-medium mb-1">暂无关键词</p>
          <p class="text-gray-500 text-sm">
            {{ keywords.length === 0 ? '立即创建第一个关键词，开始 GEO 优化之旅' : '没有匹配的关键词，请调整筛选条件' }}
          </p>
        </div>
        <Button v-if="keywords.length === 0" @click="openCreateModal" variant="primary">
          <PlusIcon class="w-4 h-4" />
          创建第一个关键词
        </Button>
      </div>

      <!-- 表格内容 -->
      <div v-else class="overflow-x-auto">
        <table class="w-full">
          <thead>
            <tr class="border-b border-border">
              <th class="text-left px-5 py-3 text-xs font-medium text-gray-500 uppercase tracking-wider">关键词</th>
              <th class="text-left px-5 py-3 text-xs font-medium text-gray-500 uppercase tracking-wider">意图层级</th>
              <th class="text-left px-5 py-3 text-xs font-medium text-gray-500 uppercase tracking-wider">状态</th>
              <th class="text-left px-5 py-3 text-xs font-medium text-gray-500 uppercase tracking-wider">季节标签</th>
              <th class="text-left px-5 py-3 text-xs font-medium text-gray-500 uppercase tracking-wider">创建时间</th>
              <th class="text-right px-5 py-3 text-xs font-medium text-gray-500 uppercase tracking-wider">操作</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-border">
            <tr
              v-for="kw in filteredKeywords"
              :key="kw.id"
              class="hover:bg-surface-200/60 transition-colors"
            >
              <td class="px-5 py-3.5">
                <span class="text-sm text-white font-medium">{{ kw.keyword }}</span>
              </td>
              <td class="px-5 py-3.5">
                <Badge :variant="tierVariant(kw.intent_tier)">{{ kw.intent_tier }}</Badge>
              </td>
              <td class="px-5 py-3.5">
                <Badge :variant="statusVariant(kw.status)">{{ statusLabel(kw.status) }}</Badge>
              </td>
              <td class="px-5 py-3.5">
                <div class="flex flex-wrap gap-1">
                  <span
                    v-for="tag in kw.seasonal_tags"
                    :key="tag"
                    class="inline-flex items-center px-1.5 py-0.5 rounded text-xs bg-surface-300 text-gray-400 border border-border"
                  >{{ tag }}</span>
                  <span v-if="kw.seasonal_tags.length === 0" class="text-gray-600 text-xs">—</span>
                </div>
              </td>
              <td class="px-5 py-3.5 text-sm text-gray-500">{{ formatDate(kw.created_at) }}</td>
              <td class="px-5 py-3.5">
                <div class="flex items-center justify-end gap-1">
                  <button
                    @click="openEditModal(kw)"
                    class="p-1.5 text-gray-500 hover:text-white hover:bg-surface-300 rounded-lg transition-colors"
                    title="编辑"
                  >
                    <PencilIcon class="w-4 h-4" />
                  </button>
                  <button
                    @click="confirmDelete(kw)"
                    class="p-1.5 text-gray-500 hover:text-red-400 hover:bg-red-500/10 rounded-lg transition-colors"
                    title="删除"
                  >
                    <Trash2Icon class="w-4 h-4" />
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- 底部计数 -->
      <div v-if="filteredKeywords.length > 0" class="px-5 py-3 border-t border-border text-xs text-gray-600">
        共 {{ filteredKeywords.length }} 条{{ keywords.length !== filteredKeywords.length ? `（已过滤，总计 ${keywords.length} 条）` : '' }}
      </div>
    </div>

    <!-- 创建/编辑模态框 -->
    <Modal v-model="showModal" :title="editingKeyword ? '编辑关键词' : '新建关键词'" size="sm">
      <form @submit.prevent="saveKeyword" class="space-y-4">
        <!-- 关键词文本 -->
        <div>
          <label class="block text-xs font-medium text-gray-400 mb-1.5">关键词 <span class="text-red-400">*</span></label>
          <input
            v-model="form.keyword"
            type="text"
            required
            placeholder="输入关键词文本"
            class="w-full bg-surface-200 border border-border text-white text-sm rounded-lg px-3 py-2.5 focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary/30 transition-colors"
          />
        </div>

        <!-- 意图层级 -->
        <div>
          <label class="block text-xs font-medium text-gray-400 mb-1.5">意图层级 <span class="text-red-400">*</span></label>
          <select
            v-model="form.intent_tier"
            required
            class="w-full bg-surface-200 border border-border text-white text-sm rounded-lg px-3 py-2.5 focus:outline-none focus:border-primary transition-colors"
          >
            <option value="">请选择…</option>
            <option value="T1">T1 — 高意图（直接购买/决策词）</option>
            <option value="T2">T2 — 中意图（调研/比较词）</option>
            <option value="T3">T3 — 低意图（泛流量/品牌认知词）</option>
          </select>
        </div>

        <!-- 状态 -->
        <div>
          <label class="block text-xs font-medium text-gray-400 mb-1.5">状态</label>
          <select
            v-model="form.status"
            class="w-full bg-surface-200 border border-border text-white text-sm rounded-lg px-3 py-2.5 focus:outline-none focus:border-primary transition-colors"
          >
            <option value="active">活跃</option>
            <option value="paused">暂停</option>
            <option value="archived">归档</option>
          </select>
        </div>

        <!-- 季节标签 -->
        <div>
          <label class="block text-xs font-medium text-gray-400 mb-1.5">季节标签（可选，回车添加）</label>
          <div class="flex flex-wrap gap-1.5 mb-2">
            <span
              v-for="(tag, i) in form.seasonal_tags"
              :key="i"
              class="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-xs bg-surface-300 text-gray-300 border border-border"
            >
              {{ tag }}
              <button type="button" @click="removeTag(i)" class="text-gray-500 hover:text-red-400">
                <XIcon class="w-3 h-3" />
              </button>
            </span>
          </div>
          <input
            v-model="tagInput"
            type="text"
            placeholder="如：春节、情人节… 回车添加"
            class="w-full bg-surface-200 border border-border text-white text-sm rounded-lg px-3 py-2 focus:outline-none focus:border-primary transition-colors"
            @keydown.enter.prevent="addTag"
          />
        </div>
      </form>

      <template #footer>
        <Button variant="ghost" size="sm" @click="showModal = false" :disabled="saving">取消</Button>
        <Button variant="primary" size="sm" @click="saveKeyword" :loading="saving">
          {{ editingKeyword ? '保存修改' : '创建关键词' }}
        </Button>
      </template>
    </Modal>

    <!-- 删除确认对话框 -->
    <Modal v-model="showDeleteConfirm" title="确认删除" size="sm" :close-on-backdrop="false">
      <p class="text-gray-300 text-sm">
        确定要删除关键词 <span class="text-white font-semibold">「{{ deletingKeyword?.keyword }}」</span> 吗？
        此操作不可撤销，相关历史数据将保留。
      </p>
      <template #footer>
        <Button variant="ghost" size="sm" @click="showDeleteConfirm = false" :disabled="deleting">取消</Button>
        <Button variant="danger" size="sm" @click="doDelete" :loading="deleting">删除</Button>
      </template>
    </Modal>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute } from 'vue-router'
import {
  Plus as PlusIcon,
  Search as SearchIcon,
  Pencil as PencilIcon,
  Trash2 as Trash2Icon,
  Tags as TagsIcon,
  AlertCircle as AlertCircleIcon,
  X as XIcon,
} from 'lucide-vue-next'
import { keywordsApi } from '@/api/keywords'
import { useToastStore } from '@/stores/toast'
import Badge from '@/components/ui/Badge.vue'
import Modal from '@/components/ui/Modal.vue'
import Button from '@/components/ui/Button.vue'
import type { IntentTier, Keyword, KeywordStatus } from '@/types'

const route = useRoute()
const toast = useToastStore()

// 从路由参数取 clientId
const clientId = computed(() => route.params.clientId as string)

// ── 列表状态 ────────────────────────────────────────────────────────────────

const keywords = ref<Keyword[]>([])
const loading = ref(false)
const error = ref('')

// 筛选条件
const filterTier = ref('')
const filterStatus = ref('')
const searchText = ref('')

const filteredKeywords = computed(() => {
  return keywords.value.filter((kw) => {
    if (filterTier.value && kw.intent_tier !== filterTier.value) return false
    if (filterStatus.value && kw.status !== filterStatus.value) return false
    if (searchText.value && !kw.keyword.toLowerCase().includes(searchText.value.toLowerCase())) return false
    return true
  })
})

async function loadKeywords() {
  if (!clientId.value) return
  loading.value = true
  error.value = ''
  try {
    const res = await keywordsApi.list(clientId.value)
    keywords.value = res.data
  } catch (e: unknown) {
    error.value = '加载关键词失败，请稍后重试'
    toast.error('加载关键词失败')
  } finally {
    loading.value = false
  }
}

onMounted(() => loadKeywords())
watch(clientId, () => loadKeywords())

// ── 格式化工具 ───────────────────────────────────────────────────────────────

function formatDate(iso: string) {
  if (!iso) return '—'
  return new Date(iso).toLocaleDateString('zh-CN', { month: '2-digit', day: '2-digit', year: 'numeric' })
}

function tierVariant(tier: IntentTier): 'danger' | 'warning' | 'info' {
  return tier === 'T1' ? 'danger' : tier === 'T2' ? 'warning' : 'info'
}

function statusVariant(s: KeywordStatus): 'success' | 'gray' | 'purple' {
  return s === 'active' ? 'success' : s === 'paused' ? 'gray' : 'purple'
}

function statusLabel(s: KeywordStatus): string {
  return s === 'active' ? '活跃' : s === 'paused' ? '暂停' : '归档'
}

// ── 创建/编辑 ────────────────────────────────────────────────────────────────

const showModal = ref(false)
const editingKeyword = ref<Keyword | null>(null)
const saving = ref(false)
const tagInput = ref('')

const form = ref({
  keyword: '',
  intent_tier: '' as IntentTier | '',
  status: 'active' as KeywordStatus,
  seasonal_tags: [] as string[],
})

function openCreateModal() {
  editingKeyword.value = null
  form.value = { keyword: '', intent_tier: '', status: 'active', seasonal_tags: [] }
  tagInput.value = ''
  showModal.value = true
}

function openEditModal(kw: Keyword) {
  editingKeyword.value = kw
  form.value = {
    keyword: kw.keyword,
    intent_tier: kw.intent_tier,
    status: kw.status,
    seasonal_tags: [...kw.seasonal_tags],
  }
  tagInput.value = ''
  showModal.value = true
}

function addTag() {
  const tag = tagInput.value.trim()
  if (tag && !form.value.seasonal_tags.includes(tag)) {
    form.value.seasonal_tags.push(tag)
  }
  tagInput.value = ''
}

function removeTag(i: number) {
  form.value.seasonal_tags.splice(i, 1)
}

async function saveKeyword() {
  if (!form.value.keyword.trim() || !form.value.intent_tier) {
    toast.warning('请填写关键词文本并选择意图层级')
    return
  }
  saving.value = true
  try {
    if (editingKeyword.value) {
      await keywordsApi.update(clientId.value, editingKeyword.value.id, {
        keyword: form.value.keyword.trim(),
        intent_tier: form.value.intent_tier as IntentTier,
        status: form.value.status,
        seasonal_tags: form.value.seasonal_tags,
      })
      toast.success('关键词已更新')
    } else {
      await keywordsApi.create(clientId.value, {
        keyword: form.value.keyword.trim(),
        intent_tier: form.value.intent_tier as IntentTier,
        status: form.value.status,
        seasonal_tags: form.value.seasonal_tags,
      })
      toast.success('关键词创建成功')
    }
    showModal.value = false
    await loadKeywords()
  } catch (e: unknown) {
    toast.error('操作失败，请稍后重试')
  } finally {
    saving.value = false
  }
}

// ── 删除 ─────────────────────────────────────────────────────────────────────

const showDeleteConfirm = ref(false)
const deletingKeyword = ref<Keyword | null>(null)
const deleting = ref(false)

function confirmDelete(kw: Keyword) {
  deletingKeyword.value = kw
  showDeleteConfirm.value = true
}

async function doDelete() {
  if (!deletingKeyword.value) return
  deleting.value = true
  try {
    await keywordsApi.delete(clientId.value, deletingKeyword.value.id)
    toast.success('关键词已删除')
    showDeleteConfirm.value = false
    await loadKeywords()
  } catch (e: unknown) {
    toast.error('删除失败，请稍后重试')
  } finally {
    deleting.value = false
  }
}
</script>
