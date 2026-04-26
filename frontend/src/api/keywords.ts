import http from './http'
import type { Keyword, KeywordCreateRequest, KeywordUpdateRequest } from '@/types'

export const keywordsApi = {
  /** 获取关键词列表，支持按 intent_tier / status 过滤 */
  list(clientId: string, params?: { intent_tier?: string; status?: string }) {
    return http.get<Keyword[]>(`/api/v1/clients/${clientId}/keywords/`, { params })
  },

  /** 创建关键词 */
  create(clientId: string, data: KeywordCreateRequest) {
    return http.post<Keyword>(`/api/v1/clients/${clientId}/keywords/`, data)
  },

  /** 更新关键词（部分更新） */
  update(clientId: string, keywordId: string, data: KeywordUpdateRequest) {
    return http.patch<Keyword>(`/api/v1/clients/${clientId}/keywords/${keywordId}`, data)
  },

  /** 删除关键词 */
  delete(clientId: string, keywordId: string) {
    return http.delete(`/api/v1/clients/${clientId}/keywords/${keywordId}`)
  },
}
