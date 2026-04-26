<template>
  <!-- 根据路由 meta.layout 切换布局：blank 用于登录页，其余用 DefaultLayout -->
  <BlankLayout v-if="route.meta.layout === 'blank'">
    <RouterView />
  </BlankLayout>
  <DefaultLayout v-else>
    <RouterView />
  </DefaultLayout>
  <!-- 全局 Toast 通知 -->
  <ToastContainer />
</template>

<script setup lang="ts">
import { useRoute, RouterView } from 'vue-router'
import BlankLayout from '@/layouts/BlankLayout.vue'
import DefaultLayout from '@/layouts/DefaultLayout.vue'
import ToastContainer from '@/components/ui/Toast.vue'

const route = useRoute()
</script>
