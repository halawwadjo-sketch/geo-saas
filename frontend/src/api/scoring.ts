import http from './http'
import type { DiagnosticIssue, ScoreRecord } from '@/types'

export const scoringApi = {
  /** 获取各引擎最新评分 */
  latest(clientId: string, engine?: string) {
    return http.get<ScoreRecord[]>(`/api/v1/clients/${clientId}/scoring/latest`, {
      params: engine ? { engine } : undefined,
    })
  },

  /** 获取历史评分趋势，默认 30 天 */
  history(clientId: string, days = 30, engine?: string) {
    return http.get<ScoreRecord[]>(`/api/v1/clients/${clientId}/scoring/history`, {
      params: { days, ...(engine ? { engine } : {}) },
    })
  },

  /** 获取诊断问题列表，可按 status 过滤 */
  diagnoses(clientId: string, status?: string) {
    return http.get<DiagnosticIssue[]>(`/api/v1/clients/${clientId}/scoring/diagnoses`, {
      params: status ? { status } : undefined,
    })
  },

  /** 触发重新计算评分 */
  recompute(clientId: string) {
    return http.post<{ task_id: string }>(`/api/v1/clients/${clientId}/scoring/recompute`)
  },
}
