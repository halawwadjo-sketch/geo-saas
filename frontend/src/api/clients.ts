import http from './http'
import type { Client, PaginatedResponse } from '@/types'

export const clientsApi = {
  list(page = 1, limit = 20) {
    return http.get<PaginatedResponse<Client>>('/api/v1/clients', { params: { page, limit } })
  },

  get(id: number) {
    return http.get<Client>(`/api/v1/clients/${id}`)
  },

  create(data: Partial<Client>) {
    return http.post<Client>('/api/v1/clients', data)
  },

  update(id: number, data: Partial<Client>) {
    return http.put<Client>(`/api/v1/clients/${id}`, data)
  },

  delete(id: number) {
    return http.delete(`/api/v1/clients/${id}`)
  },
}
