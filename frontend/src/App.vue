<template>
  <!-- 根据路由 meta.layout 切换布局：blank 用于登录页，其余用 DefaultLayout -->
  <BlankLayout v-if="route.meta.layout === 'blank'">
    <RouterView />
  </BlankLayout>
  <DefaultLayout v-else>
    <RouterView />
  </DefaultLayout>
</template>

<script setup lang="ts">
import { useRoute, RouterView } from 'vue-router'
import BlankLayout from '@/layouts/BlankLayout.vue'
import DefaultLayout from '@/layouts/DefaultLayout.vue'

const route = useRoute()
</script>
