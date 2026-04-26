// ==================== 通用 ====================

export interface ApiResponse<T> {
  data: T
  message?: string
  success: boolean
}

export interface PaginatedResponse<T> {
  items: T[]
  total: number
  page: number
  limit: number
}

// ==================== 认证 ====================

export interface LoginRequest {
  username: string
  password: string
}

export interface TokenResponse {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in?: number
}

export interface RefreshResponse {
  access_token: string
}

// User.id 为 UUID 字符串，role 与后端对齐
export interface User {
  id: string
  username: string
  role: 'admin' | 'viewer'
  client_ids: string[]
}

// ==================== 客户 ====================

// Client.id 为 UUID 字符串（后端返回），简化字段用于 demo
export interface Client {
  id: string
  name: string
}

// ==================== 关键词 ====================

export type IntentTier = 'T1' | 'T2' | 'T3'
export type KeywordStatus = 'active' | 'paused' | 'archived'

export interface Keyword {
  id: string          // UUID 字符串
  client_id: string
  keyword: string
  intent_tier: IntentTier
  status: KeywordStatus
  seasonal_tags: string[]
  cluster_id: string | null
  created_at: string
  updated_at: string
}

export interface KeywordCreateRequest {
  keyword: string
  intent_tier: IntentTier
  status?: KeywordStatus
  seasonal_tags?: string[]
}

export interface KeywordUpdateRequest {
  keyword?: string
  intent_tier?: IntentTier
  status?: KeywordStatus
  seasonal_tags?: string[]
}

// ==================== 评分 ====================

// 单条评分记录（/scoring/latest 和 /scoring/history 返回的元素）
export interface ScoreRecord {
  id: string
  engine: string
  total_score: number
  dimension_scores: Record<string, number>
  confidence_levels: Record<string, number>
  created_at: string
}

// 诊断问题（/scoring/diagnoses 返回的元素）
export interface DiagnosticIssue {
  id: string
  dimension: string
  severity: 'critical' | 'high' | 'medium' | 'low'
  impact_score: number
  fix_suggestion: string | null
  fix_difficulty: string | null
  expected_gain: number | null
  status: 'open' | 'in_progress' | 'resolved' | 'wont_fix'
  created_at: string
}

// ==================== 内容 ====================

export type ContentStatus = 'draft' | 'reviewing' | 'approved' | 'published' | 'rejected'

export interface ContentItem {
  id: string          // UUID 字符串
  client_id: string
  platform: string
  content_type: string
  target_engine: string
  content_text: string
  variant_index: number
  quality_check: Record<string, unknown>
  ai_trace_flags: Record<string, unknown>
  sensitive_flags: Record<string, unknown>
  status: ContentStatus
  created_at: string
  updated_at: string
}

export interface ContentGenerateRequest {
  platform: string
  content_type: string
  target_engine?: string
  variant_count?: number
}

export interface ContentUpdateStatusRequest {
  status: ContentStatus
}

// ==================== 报告 ====================

export interface ReportSnapshot {
  id: string          // UUID 字符串
  label: string
  period_start: string
  period_end: string
  created_at: string
}

export interface ReportSnapshotDetail extends ReportSnapshot {
  snapshot_data: Record<string, unknown>
}

export interface GenerateReportRequest {
  label: string
}

// ==================== 系统配置 ====================

export interface LlmConfig {
  base_url: string
  api_key_masked: string
  has_api_key: boolean
  model: string
  max_tokens: number
  temperature: number
  enabled: boolean
}

export interface LlmConfigUpdateRequest {
  base_url: string
  api_key?: string
  model: string
  max_tokens: number
  temperature: number
  enabled: boolean
}

export interface LlmTestResponse {
  success: boolean
  reply?: string
  error?: string
}

// ==================== Dashboard ====================

export interface CollectionStatus {
  status: string
  total_collected: number
  last_run?: string
}

export interface CollectionResult {
  id: string
  client_id: string
  keyword?: string
  source?: string
  title?: string
  content?: string
  collected_at: string
  [key: string]: unknown
}
