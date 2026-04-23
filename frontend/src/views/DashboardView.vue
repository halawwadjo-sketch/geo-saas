<template>
  <div class="space-y-6">
    <!-- 统计卡片 -->
    <div class="grid grid-cols-1 sm:grid-cols-3 gap-4">
      <div class="bg-surface-50 border border-border rounded-xl p-5">
        <p class="text-xs text-gray-500 uppercase tracking-wider mb-1">采集状态</p>
        <p
          class="text-2xl font-bold"
          :class="statusInfo.color"
        >
          {{ statusInfo.label }}
        </p>
        <p class="text-xs text-gray-600 mt-1">{{ statusInfo.lastRun }}</p>
      </div>

      <div class="bg-surface-50 border border-border rounded-xl p-5">
        <p class="text-xs text-gray-500 uppercase tracking-wider mb-1">总采集条数</p>
        <p class="text-2xl font-bold text-white">{{ totalCount }}</p>
        <p class="text-xs text-gray-600 mt-1">当前客户</p>
      </div>

      <div class="bg-surface-50 border border-border rounded-xl p-5">
        <p class="text-xs text-gray-500 uppercase tracking-wider mb-1">当前客户 ID</p>
        <p class="text-sm font-mono text-primary truncate" :title="clientId">
          {{ clientId ? clientId.slice(0, 8) + '…' : '未选择' }}
        </p>
        <p class="text-xs text-gray-600 mt-1">{{ clientName }}</p>
      </div>
    </div>

    <!-- 最近采集结果列表 -->
    <div class="bg-surface-50 border border-border rounded-xl overflow-hidden">
      <div class="px-5 py-4 border-b border-border flex items-center justify-between">
        <h2 class="text-sm font-semibold text-white">最近采集结果（最新 20 条）</h2>
        <button
          @click="loadData"
          :disabled="loading"
          class="text-xs text-primary hover:text-primary-400 disabled:opacity-50 transition-colors"
        >
          {{ loading ? '加载中…' : '刷新' }}
        </button>
      </div>

      <!-- 加载中 -->
      <div v-if="loading" class="px-5 py-8 text-center text-gray-500 text-sm">
        加载中…
      </div>

      <!-- 错误 -->
      <div v-else-if="error" class="px-5 py-6 text-center text-red-400 text-sm">
        {{ error }}
      </div>

      <!-- 无数据 -->
      <div v-else-if="results.length === 0" class="px-5 py-8 text-center text-gray-500 text-sm">
        暂无采集数据
      </div>

      <!-- 数据列表 -->
      <div v-else class="divide-y divide-border">
        <div
          v-for="(item, idx) in results"
          :key="item.id ?? idx"
          class="px-5 py-3 flex items-start gap-4 hover:bg-surface-200 transition-colors"
        >
          <span class="text-gray-600 text-xs font-mono w-5 flex-shrink-0 pt-0.5">{{ idx + 1 }}</span>
          <div class="min-w-0 flex-1">
            <p class="text-sm text-white truncate font-medium">
              {{ item.title ?? item.keyword ?? '（无标题）' }}
            </p>
            <p class="text-xs text-gray-500 mt-0.5 flex gap-3">
              <span v-if="item.source">来源：{{ item.source }}</span>
              <span>{{ formatDate(item.collected_at) }}</span>
            </p>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import axios from 'axios'
import { useAuthStore } from '@/stores/auth'
import { useClientStore } from '@/stores/client'
import type { CollectionStatus, CollectionResult } from '@/types'

const authStore = useAuthStore()
const clientStore = useClientStore()

const loading = ref(false)
const error = ref('')
const collectionStatus = ref<CollectionStatus | null>(null)
const results = ref<CollectionResult[]>([])
const totalCount = ref(0)

const clientId = computed(() => clientStore.currentClientId ?? '')
const clientName = computed(() => clientStore.currentClient?.name ?? '未知')

const statusInfo = computed(() => {
  const s = collectionStatus.value
  if (!s) return { label: '—', color: 'text-gray-400', lastRun: '未知' }
  const colorMap: Record<string, string> = {
    running: 'text-yellow-400',
    idle: 'text-green-400',
    error: 'text-red-400',
  }
  return {
    label: s.status ?? '—',
    color: colorMap[s.status] ?? 'text-gray-400',
    lastRun: s.last_run ? `上次运行：${formatDate(s.last_run)}` : '尚未运行',
  }
})

function formatDate(iso: string) {
  if (!iso) return '—'
  try {
    return new Date(iso).toLocaleString('zh-CN', {
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
    })
  } catch {
    return iso
  }
}

async function loadData() {
  if (!clientId.value) return
  loading.value = true
  error.value = ''

  const headers = authStore.accessToken
    ? { Authorization: `Bearer ${authStore.accessToken}` }
    : {}

  try {
    // 并行拉取采集状态和采集结果
    const [statusRes, resultsRes] = await Promise.allSettled([
      axios.get('/api/v1/collection/status', { headers }),
      axios.get(`/api/v1/collection/results/${clientId.value}`, {
        headers,
        params: { limit: 20 },
      }),
    ])

    if (statusRes.status === 'fulfilled') {
      collectionStatus.value = statusRes.value.data
    }

    if (resultsRes.status === 'fulfilled') {
      const data = resultsRes.value.data
      // 兼容 { items: [...], total: N } 或直接数组
      if (Array.isArray(data)) {
        results.value = data
        totalCount.value = data.length
      } else if (data.items) {
        results.value = data.items
        totalCount.value = data.total ?? data.items.length
      } else {
        results.value = []
        totalCount.value = 0
      }
    } else {
      error.value = '加载采集结果失败，请检查后端连接'
    }
  } finally {
    loading.value = false
  }
}

// 客户切换时重新加载
watch(clientId, () => {
  if (clientId.value) loadData()
})

onMounted(() => {
  if (clientId.value) loadData()
})
</script>
