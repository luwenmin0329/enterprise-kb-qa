<template>
  <div class="transfer-tip">
    <el-icon class="tip-icon"><WarningFilled /></el-icon>
    <span>正在为您转接人工客服，请稍候～</span>
  </div>
</template>

<script setup>
// 转人工提示组件（SDD 14.1：TransferTip.vue；低置信度/投诉时展示）
import { WarningFilled } from '@element-plus/icons-vue'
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
.tip-icon { font-size: 15px; }
</style>
