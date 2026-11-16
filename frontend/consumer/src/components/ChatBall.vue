<template>
  <div
    v-show="!props.visible"
    class="chat-ball"
    :style="{ left: pos.x + 'px', top: pos.y + 'px' }"
    @pointerdown="onDown"
    @click="onClick"
  >
    <el-icon class="ball-icon"><Service /></el-icon>
    <span class="ball-text">AI客服</span>
  </div>
</template>

<script setup>
// AI 客服悬浮球：点击打开对话窗；窗口打开时自动隐藏
// 2026-09-16：缩小尺寸（64→48px），并全局挂载（消费者端所有页面可见，见 App.vue）
// 2026-09-18：支持拖拽移动（拖动不触发点击打开；位置持久化到 localStorage）
// 2026-09-18c：按用户要求改回蓝色图标球（豆包式头像球撤销）
import { reactive } from 'vue'
import { Service } from '@element-plus/icons-vue'

const props = defineProps({
  visible: { type: Boolean, default: false }
})
const emit = defineEmits(['update:visible'])

const BALL_SIZE = 48
const MARGIN = 18

// 初始位置：优先恢复上次拖拽位置，否则右下角
const saved = (() => {
  try { return JSON.parse(localStorage.getItem('zhida_ball_pos') || 'null') } catch (e) { return null }
})()
const pos = reactive({
  x: saved && Number.isFinite(saved.x) ? saved.x : window.innerWidth - BALL_SIZE - MARGIN,
  y: saved && Number.isFinite(saved.y) ? saved.y : window.innerHeight - BALL_SIZE - MARGIN
})

let dragging = false
let moved = false
let startX = 0
let startY = 0
let startPos = { x: 0, y: 0 }

function clamp(v, max) {
  return Math.min(Math.max(0, v), max)
}

function onDown(e) {
  dragging = true
  moved = false
  startX = e.clientX
  startY = e.clientY
  startPos = { x: pos.x, y: pos.y }
  window.addEventListener('pointermove', onMove)
  window.addEventListener('pointerup', onUp)
}

function onMove(e) {
  if (!dragging) return
  const dx = e.clientX - startX
  const dy = e.clientY - startY
  if (!moved && Math.abs(dx) + Math.abs(dy) > 5) moved = true
  if (moved) {
    pos.x = clamp(startPos.x + dx, window.innerWidth - BALL_SIZE)
    pos.y = clamp(startPos.y + dy, window.innerHeight - BALL_SIZE)
  }
}

function onUp() {
  dragging = false
  window.removeEventListener('pointermove', onMove)
  window.removeEventListener('pointerup', onUp)
  if (moved) localStorage.setItem('zhida_ball_pos', JSON.stringify({ x: pos.x, y: pos.y }))
}

function onClick() {
  if (moved) return
  emit('update:visible', true)
}
</script>

<style scoped>
.chat-ball {
  position: fixed;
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
  user-select: none;
  touch-action: none;
  transition: transform 0.15s;
}
.chat-ball:hover { transform: scale(1.06); }
.ball-icon { font-size: 18px; pointer-events: none; }
.ball-text { font-size: 9px; letter-spacing: 0.5px; pointer-events: none; }
</style>
