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

export interface Keyword {
  id: number
  client_id: string
  keyword: string
  category?: string
  search_volume?: number
  difficulty?: number
  created_at: string
}

export interface KeywordCreateRequest {
  keyword: string
  category?: string
}

// ==================== 评分 ====================

export interface ScoreRecord {
  id: number
  client_id: string
  keyword_id: number
  keyword: string
  score: number
  rank?: number
  source: string
  recorded_at: string
}

export interface ScoreTrend {
  date: string
  score: number
  keyword: string
}

export interface ScoreOverview {
  client_id: string
  avg_score: number
  total_keywords: number
  top_keywords: ScoreRecord[]
  trend: ScoreTrend[]
}

// ==================== 诊断 ====================

export interface Diagnosis {
  id: number
  client_id: string
  title: string
  severity: 'critical' | 'warning' | 'info'
  category: string
  description: string
  recommendation: string
  status: 'open' | 'resolved' | 'ignored'
  created_at: string
}

// ==================== 内容 ====================

export interface ContentItem {
  id: number
  client_id: string
  keyword_id?: number
  keyword?: string
  title: string
  content: string
  status: 'draft' | 'generating' | 'ready' | 'published'
  word_count?: number
  created_at: string
  updated_at: string
}

export interface ContentGenerateRequest {
  keyword_id: number
  title?: string
  tone?: string
  length?: number
}

// ==================== 报告 ====================

export interface Report {
  id: number
  client_id: string
  title: string
  type: 'weekly' | 'monthly' | 'custom'
  status: 'generating' | 'ready' | 'failed'
  file_url?: string
  period_start: string
  period_end: string
  created_at: string
}

export interface ReportGenerateRequest {
  type: 'weekly' | 'monthly' | 'custom'
  period_start?: string
  period_end?: string
  title?: string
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
