import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { authApi } from '@/api/auth'
import type { User, LoginRequest } from '@/types'

const ACCESS_TOKEN_KEY = 'geo_access_token'
const REFRESH_TOKEN_KEY = 'geo_refresh_token'
const USERNAME_KEY = 'geo_username'

/**
 * 从 JWT payload 本地解码用户信息
 * 后端无 /api/v1/auth/me 端点，直接解析 token 获取 sub/role/client_ids
 */
function decodeJwtPayload(token: string): Record<string, unknown> | null {
  try {
    const parts = token.split('.')
    if (parts.length !== 3) return null
    const payload = parts[1]
    // base64url 转 base64
    const base64 = payload.replace(/-/g, '+').replace(/_/g, '/')
    const json = decodeURIComponent(
      atob(base64)
        .split('')
        .map((c) => '%' + ('00' + c.charCodeAt(0).toString(16)).slice(-2))
        .join(''),
    )
    return JSON.parse(json)
  } catch {
    return null
  }
}

/**
 * 根据 JWT token 构造 User 对象
 * sub → id，role → 角色（admin/viewer），client_ids → 客户 ID 列表
 */
function buildUserFromToken(token: string, username?: string): User | null {
  const payload = decodeJwtPayload(token)
  if (!payload) return null
  return {
    id: String(payload.sub ?? ''),
    username: username ?? String(payload.username ?? payload.sub ?? '用户'),
    role: (payload.role === 'admin' ? 'admin' : 'viewer') as 'admin' | 'viewer',
    client_ids: Array.isArray(payload.client_ids)
      ? (payload.client_ids as string[])
      : [],
  }
}

export const useAuthStore = defineStore('auth', () => {
  const accessToken = ref<string | null>(localStorage.getItem(ACCESS_TOKEN_KEY))
  const refreshToken = ref<string | null>(localStorage.getItem(REFRESH_TOKEN_KEY))
  const user = ref<User | null>(null)
  const loading = ref(false)

  const isAuthenticated = computed(() => !!accessToken.value)
  const isAdmin = computed(() => user.value?.role === 'admin')

  function setTokens(access: string, refresh: string) {
    accessToken.value = access
    refreshToken.value = refresh
    localStorage.setItem(ACCESS_TOKEN_KEY, access)
    localStorage.setItem(REFRESH_TOKEN_KEY, refresh)
  }

  function clearTokens() {
    accessToken.value = null
    refreshToken.value = null
    localStorage.removeItem(ACCESS_TOKEN_KEY)
    localStorage.removeItem(REFRESH_TOKEN_KEY)
    localStorage.removeItem(USERNAME_KEY)
  }

  /**
   * 从当前 accessToken 本地解码并设置 user，不发 HTTP 请求
   */
  function fetchMe() {
    if (!accessToken.value) return
    const storedUsername = localStorage.getItem(USERNAME_KEY) ?? undefined
    const decoded = buildUserFromToken(accessToken.value, storedUsername)
    if (decoded) {
      user.value = decoded
    }
  }

  async function login(credentials: LoginRequest) {
    loading.value = true
    try {
      const res = await authApi.login(credentials)
      const { access_token, refresh_token } = res.data
      setTokens(access_token, refresh_token)
      // 保存 username（后端 token payload 可能不含可读用户名）
      localStorage.setItem(USERNAME_KEY, credentials.username)
      // 本地解码构造 user
      const decoded = buildUserFromToken(access_token, credentials.username)
      if (decoded) {
        user.value = decoded
      }
    } finally {
      loading.value = false
    }
  }

  async function doRefresh(): Promise<string> {
    if (!refreshToken.value) throw new Error('无刷新令牌')
    const res = await authApi.refresh(refreshToken.value)
    const newToken = res.data.access_token
    accessToken.value = newToken
    localStorage.setItem(ACCESS_TOKEN_KEY, newToken)
    return newToken
  }

  function logout() {
    clearTokens()
    user.value = null
  }

  /**
   * 应用初始化时调用：若 localStorage 中有 token，本地解码恢复 user
   */
  function init() {
    if (accessToken.value && !user.value) {
      fetchMe()
    }
  }

  return {
    accessToken,
    refreshToken,
    user,
    loading,
    isAuthenticated,
    isAdmin,
    login,
    logout,
    doRefresh,
    fetchMe,
    init,
  }
})
