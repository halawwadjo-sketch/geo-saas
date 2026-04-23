import http from './http'
import type { ScoreOverview, ScoreRecord, PaginatedResponse } from '@/types'

export const scoringApi = {
  overview(clientId: number) {
    return http.get<ScoreOverview>(`/api/v1/clients/${clientId}/scoring/overview`)
  },

  list(clientId: number, page = 1, limit = 50) {
    return http.get<PaginatedResponse<ScoreRecord>>(`/api/v1/clients/${clientId}/scoring`, {
      params: { page, limit },
    })
  },

  trend(clientId: number, days = 30) {
    return http.get<ScoreRecord[]>(`/api/v1/clients/${clientId}/scoring/trend`, {
      params: { days },
    })
  },
}
