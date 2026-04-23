import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import type { Client } from '@/types'

// 硬编码的 demo 客户 ID（与后端种子数据一致）
const DEMO_CLIENT_ID = '780690fa-eb74-47b0-b340-98d3d95f3e72'
const CURRENT_CLIENT_KEY = 'geo_current_client'

export const useClientStore = defineStore('client', () => {
  // Client.id 为 UUID 字符串，不是数字
  const clients = ref<Client[]>([])
  const currentClientId = ref<string | null>(
    localStorage.getItem(CURRENT_CLIENT_KEY) ?? null,
  )
  const loading = ref(false)

  const currentClient = computed(() =>
    clients.value.find((c) => c.id === currentClientId.value) ?? null,
  )

  /**
   * 从 auth store 的 JWT client_ids 读取可用客户列表
   * 后端没有 /api/v1/clients 列表端点，直接用 JWT 中的 client_ids 构造
   */
  function initClientsFromJwt(clientIds: string[]) {
    if (clientIds.length === 0) {
      // fallback：使用 demo client id
      clients.value = [{ id: DEMO_CLIENT_ID, name: '示例咖啡 · 外滩旗舰店' }]
    } else {
      clients.value = clientIds.map((id, idx) => ({
        id,
        name: idx === 0 ? '示例咖啡 · 外滩旗舰店' : `客户 ${idx + 1}`,
      }))
    }
    // 自动选第一个
    if (!currentClientId.value || !clients.value.find((c) => c.id === currentClientId.value)) {
      setCurrentClient(clients.value[0]?.id ?? null)
    }
  }

  function setCurrentClient(id: string | null) {
    currentClientId.value = id
    if (id) {
      localStorage.setItem(CURRENT_CLIENT_KEY, id)
    } else {
      localStorage.removeItem(CURRENT_CLIENT_KEY)
    }
  }

  return {
    clients,
    currentClientId,
    currentClient,
    loading,
    initClientsFromJwt,
    setCurrentClient,
  }
})
