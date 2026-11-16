<template>
  <div class="transfer-tip" :class="{ done: done }">
    <el-icon class="tip-icon"><WarningFilled v-if="!done" /><SuccessFilled v-else /></el-icon>
    <span>{{ done ? '已为您接入人工客服，稍后回复～' : '正在为您转接人工客服，请稍候～' }}</span>
  </div>
</template>

<script setup>
// 转人工提示组件（SDD 14.1：TransferTip.vue；低置信度/投诉时展示）
// done=true：人工客服已接入（转人工闭环后状态，2026-09-16）
import { WarningFilled, SuccessFilled } from '@element-plus/icons-vue'
defineProps({
  done: { type: Boolean, default: false }
})
</script>

<style scoped>
.transfer-tip {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 10px 0 10px 46px;
  padding: 8px 14px;
  background: #fff7e6;
  border: 1px solid #ffd591;
  border-radius: 8px;
  color: #ad6800;
  font-size: 13px;
}
.transfer-tip.done {
  background: #f6ffed;
  border-color: #b7eb8f;
  color: #389e0d;
}
.tip-icon { font-size: 15px; }
</style>
