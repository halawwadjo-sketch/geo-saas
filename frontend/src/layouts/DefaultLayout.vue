<template>
  <div class="flex h-screen bg-surface overflow-hidden">
    <!-- 左侧导航 -->
    <aside class="w-60 flex-shrink-0 flex flex-col bg-surface-50 border-r border-border">
      <!-- Logo -->
      <div class="h-16 flex items-center px-6 border-b border-border">
        <div class="flex items-center gap-2.5">
          <div class="w-8 h-8 rounded-lg bg-primary flex items-center justify-center shadow-glow-sm">
            <span class="text-white font-bold text-sm">G</span>
          </div>
          <span class="font-semibold text-white tracking-tight">GEO SaaS</span>
        </div>
      </div>

      <!-- 客户选择器 -->
      <div class="px-4 py-3 border-b border-border">
        <label class="text-xs text-gray-500 mb-1.5 block font-medium uppercase tracking-wider">当前客户</label>
        <select
          :value="clientStore.currentClientId"
          @change="onClientChange"
          class="w-full bg-surface-200 border border-border text-white text-sm rounded-lg px-3 py-2 focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary transition-colors"
        >
          <option v-if="clientStore.clients.length === 0" :value="''">暂无客户</option>
          <option
            v-for="client in clientStore.clients"
            :key="client.id"
            :value="client.id"
          >
            {{ client.name }}
          </option>
        </select>
      </div>

      <!-- 导航菜单 -->
      <nav class="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        <NavItem to="/dashboard" icon="layout-dashboard">概览</NavItem>

        <div v-if="clientStore.currentClientId" class="pt-3 pb-1">
          <p class="text-xs text-gray-600 px-3 mb-2 uppercase tracking-wider font-medium">客户管理</p>
          <NavItem :to="`/clients/${clientStore.currentClientId}/keywords`" icon="tags">关键词</NavItem>
          <NavItem :to="`/clients/${clientStore.currentClientId}/scores`" icon="trending-up">评分趋势</NavItem>
          <NavItem :to="`/clients/${clientStore.currentClientId}/diagnoses`" icon="stethoscope">诊断</NavItem>
          <NavItem :to="`/clients/${clientStore.currentClientId}/contents`" icon="file-text">内容管理</NavItem>
          <NavItem :to="`/clients/${clientStore.currentClientId}/reports`" icon="bar-chart-2">报告中心</NavItem>
        </div>

        <div v-if="authStore.isAdmin" class="pt-3 pb-1">
          <p class="text-xs text-gray-600 px-3 mb-2 uppercase tracking-wider font-medium">系统管理</p>
          <NavItem to="/admin/llm-config" icon="cpu">LLM 配置</NavItem>
        </div>
      </nav>

      <!-- 底部用户信息 -->
      <div class="border-t border-border px-4 py-3">
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-2.5 min-w-0">
            <div class="w-8 h-8 rounded-full bg-primary/20 border border-primary/30 flex items-center justify-center flex-shrink-0">
              <span class="text-primary text-xs font-semibold">
                {{ userInitial }}
              </span>
            </div>
            <div class="min-w-0">
              <p class="text-sm text-white font-medium truncate">{{ authStore.user?.username ?? '用户' }}</p>
              <p class="text-xs text-gray-500 truncate">{{ authStore.user?.role === 'admin' ? '管理员' : '普通用户' }}</p>
            </div>
          </div>
          <button
            @click="handleLogout"
            class="text-gray-500 hover:text-white p-1.5 rounded-lg hover:bg-surface-300 transition-colors"
            title="退出登录"
          >
            <LogOutIcon class="w-4 h-4" />
          </button>
        </div>
      </div>
    </aside>

    <!-- 主内容区 -->
    <main class="flex-1 flex flex-col overflow-hidden">
      <!-- 顶部栏 -->
      <header class="h-16 flex items-center px-6 border-b border-border bg-surface-50 flex-shrink-0">
        <h1 class="text-lg font-semibold text-white">{{ pageTitle }}</h1>
      </header>

      <!-- 页面内容 -->
      <div class="flex-1 overflow-y-auto p-6">
        <slot />
      </div>
    </main>
  </div>
</template>

<script setup lang="ts">
import { computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { LogOut as LogOutIcon } from 'lucide-vue-next'
import { useAuthStore } from '@/stores/auth'
import { useClientStore } from '@/stores/client'
import NavItem from '@/components/NavItem.vue'

const authStore = useAuthStore()
const clientStore = useClientStore()
const route = useRoute()
const router = useRouter()

const pageTitle = computed(() => (route.meta.title as string) ?? 'GEO SaaS')
const userInitial = computed(() =>
  (authStore.user?.username ?? 'U').charAt(0).toUpperCase(),
)

// 登录后 user 就绪时，从 JWT client_ids 初始化客户列表
watch(
  () => authStore.user,
  (user) => {
    if (user && clientStore.clients.length === 0) {
      clientStore.initClientsFromJwt(user.client_ids)
    }
  },
  { immediate: true },
)

function onClientChange(e: Event) {
  // id 为 UUID 字符串，直接取 value
  const id = (e.target as HTMLSelectElement).value
  clientStore.setCurrentClient(id || null)
  router.push('/dashboard')
}

function handleLogout() {
  authStore.logout()
  router.push('/login')
}
</script>
