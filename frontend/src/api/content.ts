import http from './http'
import type { ContentGenerateRequest, ContentItem, ContentUpdateStatusRequest } from '@/types'

export const contentApi = {
  /** 获取内容列表，支持按 status 过滤 */
  list(clientId: string, params?: { status?: string; platform?: string; limit?: number; offset?: number }) {
    return http.get<ContentItem[]>(`/api/v1/clients/${clientId}/contents/`, { params })
  },

  /** 获取内容详情 */
  get(clientId: string, contentId: string) {
    return http.get<ContentItem>(`/api/v1/clients/${clientId}/contents/${contentId}`)
  },

  /** 同步生成内容 */
  generate(clientId: string, data: ContentGenerateRequest) {
    return http.post<ContentItem[]>(`/api/v1/clients/${clientId}/contents/generate`, data)
  },

  /** 更新内容状态 */
  updateStatus(clientId: string, contentId: string, data: ContentUpdateStatusRequest) {
    return http.patch<ContentItem>(`/api/v1/clients/${clientId}/contents/${contentId}/status`, data)
  },
}
