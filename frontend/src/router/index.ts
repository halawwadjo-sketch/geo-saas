import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const routes: RouteRecordRaw[] = [
  {
    path: '/login',
    name: 'login',
    component: () => import('@/views/LoginView.vue'),
    meta: { layout: 'blank', public: true },
  },
  {
    path: '/',
    redirect: '/dashboard',
  },
  {
    path: '/dashboard',
    name: 'dashboard',
    component: () => import('@/views/DashboardView.vue'),
    meta: { title: '概览' },
  },
  {
    path: '/clients/:clientId/keywords',
    name: 'keywords',
    component: () => import('@/views/keywords/ListView.vue'),
    meta: { title: '关键词管理' },
  },
  {
    path: '/clients/:clientId/scores',
    name: 'scores',
    component: () => import('@/views/scoring/TrendView.vue'),
    meta: { title: 'GEO 评分趋势' },
  },
  {
    path: '/clients/:clientId/diagnoses',
    name: 'diagnoses',
    component: () => import('@/views/diagnoses/ListView.vue'),
    meta: { title: '诊断报告' },
  },
  {
    path: '/clients/:clientId/contents',
    name: 'contents',
    component: () => import('@/views/content/ListView.vue'),
    meta: { title: '内容管理' },
  },
  {
    path: '/clients/:clientId/reports',
    name: 'reports',
    component: () => import('@/views/reports/ListView.vue'),
    meta: { title: '报告中心' },
  },
  {
    path: '/admin/llm-config',
    name: 'llm-config',
    component: () => import('@/views/admin/LlmConfigView.vue'),
    meta: { title: 'LLM 配置', adminOnly: true },
  },
  {
    path: '/:pathMatch(.*)*',
    redirect: '/dashboard',
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

// 路由守卫
router.beforeEach(async (to, _from, next) => {
  const authStore = useAuthStore()

  // 公开页面直接放行
  if (to.meta.public) {
    if (authStore.isAuthenticated && to.name === 'login') {
      return next('/dashboard')
    }
    return next()
  }

  // 未登录跳到 /login
  if (!authStore.isAuthenticated) {
    return next({ name: 'login', query: { redirect: to.fullPath } })
  }

  // admin-only 路由
  if (to.meta.adminOnly && !authStore.isAdmin) {
    return next('/dashboard')
  }

  return next()
})

export default router
