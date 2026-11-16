<template>
  <header class="sub-header">
    <button class="back" @click="goBack">
      <el-icon><ArrowLeft /></el-icon>
      <span>返回</span>
    </button>
    <div class="title">{{ title }}</div>
    <div class="right"><slot name="right" /></div>
  </header>
</template>

<script setup>
// 子页面顶栏（SDD 14.1：SubPageHeader.vue）：返回 + 标题 + 右侧插槽
import { useRouter } from 'vue-router'
import { ArrowLeft } from '@element-plus/icons-vue'

defineProps({
  title: { type: String, default: '' }
})

const router = useRouter()
function goBack() {
  // 有历史则回退，否则回商城首页
  if (window.history.length > 1) router.back()
  else router.replace('/')
}
</script>

<style scoped>
.sub-header {
  display: flex;
  align-items: center;
  gap: 12px;
  height: 56px;
  padding: 0 16px;
  background: #fff;
  border-bottom: 1px solid #eef0f5;
  position: sticky;
  top: 0;
  z-index: 20;
}
.back {
  display: flex;
  align-items: center;
  gap: 4px;
  border: none;
  background: none;
  font-size: 14px;
  color: #1677ff;
  cursor: pointer;
  padding: 6px 8px;
  border-radius: 6px;
}
.back:hover { background: #f0f6ff; }
.title { flex: 1; font-size: 16px; font-weight: 700; color: #1f2d3d; text-align: center; }
.right { min-width: 80px; display: flex; justify-content: flex-end; }
</style>
