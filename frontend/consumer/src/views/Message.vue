<template>
  <div class="message-page">
    <SubPageHeader title="消息">
      <template #right>
        <span class="read-all" @click="markAllRead">全部已读</span>
      </template>
    </SubPageHeader>

    <div class="notice-list">
      <div v-for="n in notices" :key="n.id" class="notice-item">
        <span v-if="!readSet.has(n.id)" class="dot"></span>
        <el-tag size="small" :type="typeMap[n.type] || 'info'" class="type">{{ n.type }}</el-tag>
        <div class="content">
          <div class="title">{{ n.title }}</div>
          <div class="time">{{ n.time }}</div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
// 消息/通知页（演示数据）
import { reactive } from 'vue'
import { ElMessage } from 'element-plus'
import SubPageHeader from '../components/SubPageHeader.vue'
import { notices } from '../data/shop'

const typeMap = { 公告: 'warning', 活动: 'danger', 客服: 'primary', 系统: 'info' }
const readSet = reactive(new Set())

function markAllRead() {
  notices.forEach((n) => readSet.add(n.id))
  ElMessage.success('已全部标记为已读')
}
</script>

<style scoped>
.message-page { min-height: 100vh; background: #f5f6fa; padding-bottom: 32px; }
.read-all { font-size: 13px; color: #8a93a6; cursor: pointer; }
.read-all:hover { color: #1677ff; }
.notice-list {
  max-width: 640px;
  margin: 16px auto 0;
  padding: 0 16px;
  background: #fff;
  border-radius: 10px;
  border: 1px solid #eef0f5;
  overflow: hidden;
}
.notice-item {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 16px;
  border-bottom: 1px solid #f2f4f8;
  position: relative;
}
.notice-item:last-child { border-bottom: none; }
.dot {
  position: absolute;
  right: 14px;
  top: 20px;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #e5484d;
}
.type { flex-shrink: 0; margin-top: 1px; }
.content { flex: 1; min-width: 0; }
.title { font-size: 14px; color: #2b3648; line-height: 1.5; padding-right: 18px; }
.time { font-size: 12px; color: #9aa3b5; margin-top: 6px; }
</style>
