import http from './http'
import type { GenerateReportRequest, ReportSnapshot, ReportSnapshotDetail } from '@/types'

export const reportsApi = {
  /** 获取报告快照列表（时间倒序） */
  list(clientId: string) {
    return http.get<ReportSnapshot[]>(`/api/v1/clients/${clientId}/reports/`)
  },

  /** 获取报告快照详情（含完整 snapshot_data） */
  get(clientId: string, snapshotId: string) {
    return http.get<ReportSnapshotDetail>(`/api/v1/clients/${clientId}/reports/${snapshotId}`)
  },

  /** 触发生成本周报告 */
  generate(clientId: string, data: GenerateReportRequest) {
    return http.post<ReportSnapshot>(`/api/v1/clients/${clientId}/reports/generate`, data)
  },
}
