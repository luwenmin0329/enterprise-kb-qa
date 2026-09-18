<template>
  <!-- 消费者端根组件：路由容器 + 全局 AI 客服悬浮球/对话窗（除登录注册页外所有页面可见） -->
  <router-view />
  <template v-if="!isAuthPage">
    <ChatBall v-model:visible="chatVisible" />
    <ChatWindow v-model:visible="chatVisible" />
  </template>
</template>

<script setup>
// App.vue：路由容器 + 全局 AI 客服（悬浮球与对话窗挂根组件，首页/搜索/购物车/订单等所有界面可用）
// chatVisible 为共享状态（src/state/chat.js），供页面组件（如首页「问AI」按钮）调用 openChat 打开
// 2026-09-18：登录/注册页（/login）不挂载 AI 客服（未登录无身份，避免游客态调用客服接口）
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import ChatBall from './components/ChatBall.vue'
import ChatWindow from './components/ChatWindow.vue'
import { chatVisible } from './state/chat'

const route = useRoute()
const isAuthPage = computed(() => route.path === '/login')
</script>

<style>
/* 全局基础样式：与商城首页统一品牌蓝（Element Plus 主色覆盖） */
:root {
  --el-color-primary: #1677ff;
  --el-color-primary-light-3: #4e9bff;
  --el-color-primary-light-5: #7ab8ff;
  --el-color-primary-light-7: #b4d6ff;
  --el-color-primary-light-8: #d3e7ff;
  --el-color-primary-light-9: #eaf2ff;
  --el-color-primary-dark-2: #0d63d9;
}
* {
  box-sizing: border-box;
  margin: 0;
  padding: 0;
}

body {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
  background-color: #f5f5f5;
  color: #333;
}

a {
  text-decoration: none;
  color: inherit;
}
</style>
