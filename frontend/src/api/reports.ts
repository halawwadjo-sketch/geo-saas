import http from './http'
import type { Report, ReportGenerateRequest, PaginatedResponse } from '@/types'

export const reportsApi = {
  list(clientId: number, page = 1, limit = 20) {
    return http.get<PaginatedResponse<Report>>(`/api/v1/clients/${clientId}/reports`, {
      params: { page, limit },
    })
  },

  generate(clientId: number, data: ReportGenerateRequest) {
    return http.post<Report>(`/api/v1/clients/${clientId}/reports/generate`, data)
  },

  downloadUrl(clientId: number, reportId: number) {
    return `${import.meta.env.VITE_API_BASE ?? 'http://localhost:8000'}/api/v1/clients/${clientId}/reports/${reportId}/download`
  },

  delete(clientId: number, reportId: number) {
    return http.delete(`/api/v1/clients/${clientId}/reports/${reportId}`)
  },
}
