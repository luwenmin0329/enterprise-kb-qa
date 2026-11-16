<template>
  <div class="msg-row" :class="role">
    <div class="avatar" :class="role">{{ role === 'user' ? '我' : (role === 'staff' ? '客服' : 'AI') }}</div>
    <div class="bubble" :class="role">
      <span v-if="role === 'staff'" class="staff-tag">人工客服</span>{{ content }}
    </div>
  </div>
</template>

<script setup>
// 消息气泡组件（SDD 14.1：MessageBubble.vue；对话窗内紧凑样式）
// role: user（消费者）/ ai（AI 客服）/ staff（人工客服，2026-09-16 转人工接入）
defineProps({
  content: { type: String, default: '' },
  role: { type: String, default: 'ai' }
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
.avatar.staff { background: linear-gradient(135deg, #13c2c2, #36cfc9); }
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
.bubble.staff {
  background: #e6fffb;
  border: 1px solid #87e8de;
  margin-left: 8px;
  border-top-left-radius: 4px;
}
.staff-tag {
  display: inline-block;
  font-size: 11px;
  color: #08979c;
  margin-right: 6px;
}
.bubble.user {
  background: linear-gradient(135deg, #1677ff, #4e9bff);
  color: #fff;
  margin-right: 8px;
  border-top-right-radius: 4px;
}
</style>
