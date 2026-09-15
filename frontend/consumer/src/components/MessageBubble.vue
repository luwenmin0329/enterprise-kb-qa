<template>
  <div class="msg-row" :class="role">
    <div class="avatar" :class="role">{{ role === 'user' ? '我' : 'AI' }}</div>
    <div class="bubble" :class="role">{{ content }}</div>
  </div>
</template>

<script setup>
// 消息气泡组件（SDD 14.1：MessageBubble.vue；对话窗内紧凑样式）
defineProps({
  content: { type: String, default: '' },
  role: { type: String, default: 'ai' } // user / ai
})
</script>

<style scoped>
.msg-row {
  display: flex;
  margin: 10px 0;
  align-items: flex-start;
}
.msg-row.user {
  flex-direction: row-reverse;
}
.avatar {
  width: 30px;
  height: 30px;
  border-radius: 50%;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  color: #fff;
}
.avatar.ai { background: linear-gradient(135deg, #1677ff, #4e9bff); }
.avatar.user { background: #9aa3b5; }
.bubble {
  max-width: 78%;
  padding: 9px 13px;
  border-radius: 10px;
  line-height: 1.6;
  font-size: 13px;
  word-break: break-word;
  white-space: pre-wrap;
}
.bubble.ai {
  background: #fff;
  border: 1px solid #e6e9f0;
  margin-left: 8px;
  border-top-left-radius: 4px;
}
.bubble.user {
  background: linear-gradient(135deg, #1677ff, #4e9bff);
  color: #fff;
  margin-right: 8px;
  border-top-right-radius: 4px;
}
</style>
