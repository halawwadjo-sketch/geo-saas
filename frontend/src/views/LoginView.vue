<template>
  <!-- 深色玻璃卡片风格登录页 -->
  <div class="w-full max-w-md px-4">
    <div class="bg-surface-50 border border-border rounded-2xl p-8 shadow-glow-sm backdrop-blur-sm">
      <!-- Logo -->
      <div class="flex flex-col items-center mb-8">
        <div class="w-12 h-12 rounded-xl bg-primary flex items-center justify-center shadow-glow mb-3">
          <span class="text-white font-bold text-xl">G</span>
        </div>
        <h1 class="text-2xl font-bold text-white tracking-tight">GEO SaaS</h1>
        <p class="text-gray-500 text-sm mt-1">AI 搜索优化平台</p>
      </div>

      <!-- 错误提示 -->
      <div
        v-if="errorMsg"
        class="mb-4 px-4 py-3 rounded-lg bg-red-500/10 border border-red-500/30 text-red-400 text-sm"
      >
        {{ errorMsg }}
      </div>

      <!-- 登录表单 -->
      <form @submit.prevent="handleLogin" class="space-y-4">
        <div>
          <label class="block text-sm font-medium text-gray-400 mb-1.5">用户名</label>
          <input
            v-model="form.username"
            type="text"
            autocomplete="username"
            placeholder="请输入用户名"
            class="w-full bg-surface-200 border border-border text-white placeholder-gray-600 rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary transition-colors"
            required
          />
        </div>

        <div>
          <label class="block text-sm font-medium text-gray-400 mb-1.5">密码</label>
          <input
            v-model="form.password"
            type="password"
            autocomplete="current-password"
            placeholder="请输入密码"
            class="w-full bg-surface-200 border border-border text-white placeholder-gray-600 rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary transition-colors"
            required
          />
        </div>

        <button
          type="submit"
          :disabled="authStore.loading"
          class="w-full bg-primary hover:bg-primary-700 disabled:opacity-60 disabled:cursor-not-allowed text-white font-semibold rounded-lg py-2.5 text-sm transition-colors shadow-glow-sm mt-2"
        >
          <span v-if="authStore.loading">登录中...</span>
          <span v-else>登 录</span>
        </button>
      </form>

      <!-- Demo 提示 -->
      <p class="mt-6 text-center text-xs text-gray-600">
        Demo 账号：<span class="text-gray-400">admin / admin123</span>
      </p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()
const router = useRouter()

const form = ref({ username: '', password: '' })
const errorMsg = ref('')

async function handleLogin() {
  errorMsg.value = ''
  try {
    await authStore.login(form.value)
    // 登录成功跳转 Dashboard
    await router.push('/dashboard')
  } catch (err: unknown) {
    const e = err as { response?: { data?: { detail?: string } }; message?: string }
    errorMsg.value =
      e?.response?.data?.detail ?? e?.message ?? '登录失败，请检查用户名和密码'
  }
}
</script>
