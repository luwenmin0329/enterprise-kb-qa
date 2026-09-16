<template>
  <div v-show="!props.visible" class="chat-ball" @click="emit('update:visible', true)">
    <el-icon class="ball-icon"><Service /></el-icon>
    <span class="ball-text">AI客服</span>
  </div>
</template>

<script setup>
// AI 客服悬浮球（右下角，参照设计稿）：点击打开对话窗；窗口打开时自动隐藏
// 2026-09-16：缩小尺寸（64→48px），并全局挂载（消费者端所有页面可见，见 App.vue）
import { Service } from '@element-plus/icons-vue'

const props = defineProps({
  visible: { type: Boolean, default: false }
})
const emit = defineEmits(['update:visible'])
</script>

<style scoped>
.chat-ball {
  position: fixed;
  right: 18px;
  bottom: 18px;
  width: 48px;
  height: 48px;
  border-radius: 50%;
  background: linear-gradient(135deg, #1677ff, #4e9bff);
  box-shadow: 0 6px 18px rgba(22, 119, 255, 0.35);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 1px;
  color: #fff;
  cursor: pointer;
  z-index: 40;
  transition: transform 0.15s;
}
.chat-ball:hover { transform: scale(1.06); }
.ball-icon { font-size: 18px; }
.ball-text { font-size: 9px; letter-spacing: 0.5px; }
</style>
