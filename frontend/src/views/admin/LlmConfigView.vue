<template>
  <div class="max-w-2xl space-y-6">
    <!-- 加载中 -->
    <div v-if="pageLoading" class="text-center py-12 text-gray-500 text-sm">
      加载配置中…
    </div>

    <template v-else>
      <!-- 配置表单 -->
      <div class="bg-surface-50 border border-border rounded-xl p-6">
        <h2 class="text-sm font-semibold text-white mb-5">LLM 服务配置</h2>

        <form @submit.prevent="handleSave" class="space-y-4">
          <!-- Base URL -->
          <div>
            <label class="block text-xs text-gray-400 mb-1.5">Base URL</label>
            <input
              v-model="form.base_url"
              type="url"
              placeholder="https://api.openai.com/v1"
              class="w-full bg-surface-200 border border-border text-white placeholder-gray-600 rounded-lg px-3 py-2.5 text-sm focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary transition-colors"
            />
          </div>

          <!-- API Key -->
          <div>
            <label class="block text-xs text-gray-400 mb-1.5">
              API Key
              <span v-if="config?.has_api_key" class="ml-2 text-green-500 font-normal">（已配置，留空不修改）</span>
            </label>
            <input
              v-model="form.api_key"
              type="password"
              :placeholder="config?.has_api_key ? '已配置，留空保持不变' : '请输入 API Key'"
              autocomplete="new-password"
              class="w-full bg-surface-200 border border-border text-white placeholder-gray-600 rounded-lg px-3 py-2.5 text-sm focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary transition-colors"
            />
          </div>

          <!-- 模型名 -->
          <div>
            <label class="block text-xs text-gray-400 mb-1.5">模型名称</label>
            <input
              v-model="form.model"
              type="text"
              placeholder="gpt-4o-mini"
              class="w-full bg-surface-200 border border-border text-white placeholder-gray-600 rounded-lg px-3 py-2.5 text-sm focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary transition-colors"
            />
          </div>

          <!-- Max Tokens + Temperature -->
          <div class="grid grid-cols-2 gap-4">
            <div>
              <label class="block text-xs text-gray-400 mb-1.5">最大 Token 数</label>
              <input
                v-model.number="form.max_tokens"
                type="number"
                min="100"
                max="32768"
                step="100"
                class="w-full bg-surface-200 border border-border text-white rounded-lg px-3 py-2.5 text-sm focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary transition-colors"
              />
            </div>
            <div>
              <label class="block text-xs text-gray-400 mb-1.5">Temperature（0 ~ 1）</label>
              <input
                v-model.number="form.temperature"
                type="number"
                min="0"
                max="1"
                step="0.1"
                class="w-full bg-surface-200 border border-border text-white rounded-lg px-3 py-2.5 text-sm focus:outline-none focus:border-primary focus:ring-1 focus:ring-primary transition-colors"
              />
            </div>
          </div>

          <!-- 启用开关 -->
          <div class="flex items-center gap-3 pt-1">
            <button
              type="button"
              @click="form.enabled = !form.enabled"
              class="relative inline-flex h-5 w-9 flex-shrink-0 rounded-full border-2 border-transparent transition-colors duration-200"
              :class="form.enabled ? 'bg-primary' : 'bg-surface-300'"
            >
              <span
                class="inline-block h-4 w-4 transform rounded-full bg-white shadow transition-transform duration-200"
                :class="form.enabled ? 'translate-x-4' : 'translate-x-0'"
              />
            </button>
            <span class="text-sm text-gray-300">{{ form.enabled ? '已启用' : '已停用' }}</span>
          </div>

          <!-- 错误/成功提示 -->
          <div v-if="saveError" class="text-red-400 text-xs px-3 py-2 bg-red-500/10 border border-red-500/20 rounded-lg">
            {{ saveError }}
          </div>
          <div v-if="saveSuccess" class="text-green-400 text-xs px-3 py-2 bg-green-500/10 border border-green-500/20 rounded-lg">
            保存成功
          </div>

          <button
            type="submit"
            :disabled="saving"
            class="w-full bg-primary hover:bg-primary-700 disabled:opacity-60 disabled:cursor-not-allowed text-white font-medium rounded-lg py-2.5 text-sm transition-colors shadow-glow-sm"
          >
            {{ saving ? '保存中…' : '保存配置' }}
          </button>
        </form>
      </div>

      <!-- 连通性测试 -->
      <div class="bg-surface-50 border border-border rounded-xl p-6">
        <h2 class="text-sm font-semibold text-white mb-4">连通性测试</h2>

        <button
          @click="handleTest"
          :disabled="testing"
          class="bg-surface-200 hover:bg-surface-300 disabled:opacity-60 disabled:cursor-not-allowed border border-border text-white font-medium rounded-lg px-5 py-2.5 text-sm transition-colors"
        >
          {{ testing ? '测试中…' : '测试连通' }}
        </button>

        <!-- 测试结果 -->
        <div v-if="testResult !== null" class="mt-4">
          <div
            class="px-4 py-3 rounded-lg text-sm"
            :class="testResult.success
              ? 'bg-green-500/10 border border-green-500/20 text-green-400'
              : 'bg-red-500/10 border border-red-500/20 text-red-400'"
          >
            <p class="font-medium mb-1">{{ testResult.success ? '连通成功' : '连通失败' }}</p>
            <p v-if="testResult.reply" class="text-xs opacity-80">回复：{{ testResult.reply }}</p>
            <p v-if="testResult.error" class="text-xs opacity-80">错误：{{ testResult.error }}</p>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { systemConfigApi } from '@/api/systemConfig'
import type { LlmConfig, LlmTestResponse } from '@/types'

const config = ref<LlmConfig | null>(null)
const pageLoading = ref(true)

const form = ref({
  base_url: '',
  api_key: '',
  model: '',
  max_tokens: 2048,
  temperature: 0.7,
  enabled: true,
})

const saving = ref(false)
const saveError = ref('')
const saveSuccess = ref(false)

const testing = ref(false)
const testResult = ref<LlmTestResponse | null>(null)

// 加载当前 LLM 配置
async function loadConfig() {
  pageLoading.value = true
  try {
    const res = await systemConfigApi.getLlmConfig()
    config.value = res.data
    // 填充表单（api_key 不回显，留空）
    form.value = {
      base_url: res.data.base_url ?? '',
      api_key: '',
      model: res.data.model ?? '',
      max_tokens: res.data.max_tokens ?? 2048,
      temperature: res.data.temperature ?? 0.7,
      enabled: res.data.enabled ?? true,
    }
  } catch (err: unknown) {
    const e = err as { response?: { data?: { detail?: string } } }
    saveError.value = e?.response?.data?.detail ?? '加载配置失败'
  } finally {
    pageLoading.value = false
  }
}

// 保存配置
async function handleSave() {
  saving.value = true
  saveError.value = ''
  saveSuccess.value = false
  try {
    const payload = { ...form.value }
    // api_key 为空时不发送（不覆盖已有 key）
    if (!payload.api_key) {
      delete payload.api_key
    }
    const res = await systemConfigApi.updateLlmConfig(payload)
    config.value = res.data
    saveSuccess.value = true
    setTimeout(() => { saveSuccess.value = false }, 3000)
  } catch (err: unknown) {
    const e = err as { response?: { data?: { detail?: string } }; message?: string }
    saveError.value = e?.response?.data?.detail ?? e?.message ?? '保存失败'
  } finally {
    saving.value = false
  }
}

// 测试连通
async function handleTest() {
  testing.value = true
  testResult.value = null
  try {
    const res = await systemConfigApi.testLlmConnection()
    testResult.value = res.data
  } catch (err: unknown) {
    const e = err as { response?: { data?: { detail?: string } }; message?: string }
    testResult.value = {
      success: false,
      error: e?.response?.data?.detail ?? e?.message ?? '请求失败',
    }
  } finally {
    testing.value = false
  }
}

onMounted(loadConfig)
</script>
