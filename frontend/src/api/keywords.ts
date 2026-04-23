import http from './http'
import type { Keyword, KeywordCreateRequest, PaginatedResponse } from '@/types'

export const keywordsApi = {
  list(clientId: number, page = 1, limit = 50) {
    return http.get<PaginatedResponse<Keyword>>(`/api/v1/clients/${clientId}/keywords`, {
      params: { page, limit },
    })
  },

  create(clientId: number, data: KeywordCreateRequest) {
    return http.post<Keyword>(`/api/v1/clients/${clientId}/keywords`, data)
  },

  delete(clientId: number, keywordId: number) {
    return http.delete(`/api/v1/clients/${clientId}/keywords/${keywordId}`)
  },

  bulkCreate(clientId: number, keywords: string[]) {
    return http.post<Keyword[]>(`/api/v1/clients/${clientId}/keywords/bulk`, { keywords })
  },
}
