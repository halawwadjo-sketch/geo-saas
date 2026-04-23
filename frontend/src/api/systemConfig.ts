import http from './http'
import type { LlmConfig, LlmConfigUpdateRequest, LlmTestResponse } from '@/types'

export const systemConfigApi = {
  getLlmConfig() {
    return http.get<LlmConfig>('/api/v1/admin/system-config/llm')
  },

  updateLlmConfig(data: LlmConfigUpdateRequest) {
    return http.put<LlmConfig>('/api/v1/admin/system-config/llm', data)
  },

  testLlmConnection() {
    return http.post<LlmTestResponse>('/api/v1/admin/system-config/llm/test')
  },
}
