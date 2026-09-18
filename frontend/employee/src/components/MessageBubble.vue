<template>
  <div class="msg-row" :class="role">
    <div class="avatar" :class="role">{{ role === 'user' ? '我' : (role === 'staff' ? '客服' : (role === 'consumer' ? '客' : 'AI')) }}</div>
    <div class="bubble-wrap">
      <div class="bubble" :class="role">
        <span v-if="role === 'staff'" class="staff-tag">人工客服</span>{{ content }}
      </div>
      <!-- 引用 / 置信度 / 反馈插槽：由员工对话页注入 -->
      <slot name="extra" />
    </div>
  </div>
</template>

<script setup>
// 消息气泡组件（SDD 14.1：MessageBubble.vue，员工端带 extra 插槽；样式与商城首页统一）
// role: user（员工提问，右侧）/ ai（AI 回答，左侧）/ staff（客服本人回复，右侧）/ consumer（消费者，左侧）
// 2026-09-17：客服本人消息改到右侧（本人视角），消费者消息在左侧（修复聊天方向反了）
defineProps({
  content: { type: String, default: '' },
  role: { type: String, default: 'ai' }
})
</script>

<style scoped>
.msg-row {
  display: flex;
  margin: 16px 0;
  align-items: flex-start;
}
.msg-row.user { flex-direction: row-reverse; }
.msg-row.staff { flex-direction: row-reverse; }
.avatar {
  width: 34px;
  height: 34px;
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
.avatar.consumer { background: #9aa3b5; }
.avatar.user { background: linear-gradient(135deg, #13c2c2, #36cfc9); }
.bubble-wrap { max-width: 74%; }
.bubble {
  padding: 10px 14px;
  border-radius: 12px;
  line-height: 1.6;
  font-size: 14px;
  word-break: break-word;
  white-space: pre-wrap;
  display: inline-block;
}
.bubble.ai {
  background: #fff;
  border: 1px solid #e6e9f0;
  border-top-left-radius: 4px;
  margin-left: 8px;
}
.bubble.staff {
  background: #e6fffb;
  border: 1px solid #87e8de;
  border-top-right-radius: 4px;
  margin-right: 8px;
}
.staff-tag {
  display: inline-block;
  font-size: 12px;
  color: #08979c;
  margin-right: 6px;
}
.bubble.consumer {
  background: #f2f3f5;
  border: 1px solid #e5e6eb;
  border-top-left-radius: 4px;
  margin-left: 8px;
}
.bubble.user {
  background: linear-gradient(135deg, #1677ff, #4e9bff);
  color: #fff;
  border-top-right-radius: 4px;
  margin-right: 8px;
}
</style>
