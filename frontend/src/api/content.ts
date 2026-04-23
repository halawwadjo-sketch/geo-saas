import http from './http'
import type { ContentItem, ContentGenerateRequest, PaginatedResponse } from '@/types'

export const contentApi = {
  list(clientId: number, page = 1, limit = 20) {
    return http.get<PaginatedResponse<ContentItem>>(`/api/v1/clients/${clientId}/contents`, {
      params: { page, limit },
    })
  },

  get(clientId: number, contentId: number) {
    return http.get<ContentItem>(`/api/v1/clients/${clientId}/contents/${contentId}`)
  },

  generate(clientId: number, data: ContentGenerateRequest) {
    return http.post<ContentItem>(`/api/v1/clients/${clientId}/contents/generate`, data)
  },

  delete(clientId: number, contentId: number) {
    return http.delete(`/api/v1/clients/${clientId}/contents/${contentId}`)
  },
}
