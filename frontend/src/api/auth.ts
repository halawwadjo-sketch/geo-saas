import http from './http'
import type { LoginRequest, TokenResponse, RefreshResponse } from '@/types'

export const authApi = {
  // 后端接收 JSON body，不是 form-urlencoded
  login(data: LoginRequest) {
    return http.post<TokenResponse>('/api/v1/auth/login', {
      username: data.username,
      password: data.password,
    })
  },

  refresh(refreshToken: string) {
    return http.post<RefreshResponse>('/api/v1/auth/refresh', { refresh_token: refreshToken })
  },

  logout() {
    return http.post('/api/v1/auth/logout')
  },

  // 注意：后端无 /api/v1/auth/me 端点
  // 用户信息从 JWT payload 本地解码，见 stores/auth.ts
}
