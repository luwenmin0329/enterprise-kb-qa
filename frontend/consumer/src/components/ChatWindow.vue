<template>
  <div v-show="props.visible" class="chat-window">
    <!-- 标题栏 -->
    <div class="chat-header">
      <div class="chat-title">
        <el-icon class="title-icon"><Service /></el-icon>
        <span>AI智能客服</span>
      </div>
      <div class="header-actions">
        <span class="header-btn" @click="clearAll">清空</span>
        <span class="header-btn" @click="refreshHistory">刷新</span>
        <span class="header-btn close" @click="emit('update:visible', false)">关闭</span>
      </div>
    </div>

    <!-- 消息区 -->
    <div ref="msgBox" class="chat-body">
      <!-- 开场问候语（参照设计稿） -->
      <div class="greeting">
        您好！我是智能客服助手<br />可以咨询售前、物流、退换货、价保等问题
      </div>

      <template v-for="(m, i) in messages" :key="i">
        <MessageBubble v-if="m.content !== ''" :content="m.content" :role="m.role" />
        <TransferTip v-if="m.needHuman && m.transferTip" :done="m.human" />
      </template>

      <div v-if="loading" class="loading">AI 正在思考…</div>
    </div>

    <!-- 输入区 -->
    <div class="chat-footer">
      <div class="input-row">
        <textarea
          v-model="input"
          class="chat-textarea"
          rows="2"
          maxlength="500"
          placeholder="请输入您的问题..."
          :disabled="loading"
          @keydown.enter.exact.prevent="send"
        ></textarea>
        <div class="input-side">
          <span class="char-count">{{ input.length }}/500</span>
          <button class="send-btn" :disabled="!input.trim() || loading" @click="send">发送</button>
        </div>
      </div>
      <div class="util-row">
        <span class="util-label">消费者身份</span>
        <el-select v-model="consumerId" size="small" class="identity-select" @change="resetSession">
          <el-option v-for="id in consumerIds" :key="id" :label="id" :value="id" />
        </el-select>
        <span class="util-spacer"></span>
        <span class="util-refresh" @click="refreshHistory">
          <el-icon><Refresh /></el-icon>刷新
        </span>
      </div>
    </div>
  </div>
</template>

<script setup>
// AI 智能客服对话窗（消费者端）：参照「网上购物商城」AI 客服弹窗样式
import { nextTick, onMounted, onUnmounted, ref } from 'vue'
import { Service, Refresh } from '@element-plus/icons-vue'
import MessageBubble from './MessageBubble.vue'
import TransferTip from './TransferTip.vue'
import { fetchHistory, sendChat, fetchHumanReplies } from '../api/chat'

const props = defineProps({
  visible: { type: Boolean, default: false }
})
const emit = defineEmits(['update:visible'])

// 会话标识（Demo：localStorage 固定；消费者身份可切换）
const consumerIds = ['cons_001', 'cons_002', 'cons_003', 'cons_004', 'cons_005']
const consumerId = ref(localStorage.getItem('zhida_consumer_id') || 'cons_001')
const sessionId = ref(localStorage.getItem('zhida_session_id') || ('sess_' + Date.now().toString(36)))

const messages = ref([])
const input = ref('')
const loading = ref(false)
const msgBox = ref(null)

// 转人工：人工客服接入后轮询员工端回复（2026-09-16）
const humanMode = ref(false)
let pollTimer = null

function resetSession() {
  sessionId.value = 'sess_' + Date.now().toString(36)
  localStorage.setItem('zhida_consumer_id', consumerId.value)
  localStorage.setItem('zhida_session_id', sessionId.value)
  stopPolling()
  humanMode.value = false
  loadHistory()
}

function clearAll() {
  messages.value = []
}

function stopPolling() {
  if (pollTimer) { clearInterval(pollTimer); pollTimer = null }
}

// 转人工后：每 4 秒拉取人工客服新回复（员工端工作台回复后此处可见）
async function pollHumanReplies() {
  if (!humanMode.value) return
  try {
    const res = await fetchHumanReplies({ sessionId: sessionId.value, consumerId: consumerId.value })
    if (res.code === 0 && res.data.serving) {
      const seen = new Set(messages.value.map((m) => m.key || ''))
      for (const r of res.data.replies || []) {
        const key = `staff_${r.ts}`
        if (!seen.has(key)) {
          messages.value.push({ role: 'staff', content: r.text, key })
          scrollBottom()
        }
      }
    }
  } catch (e) { /* 轮询失败忽略 */ }
}

function startPolling() {
  stopPolling()
  humanMode.value = true
  pollHumanReplies()
  pollTimer = setInterval(pollHumanReplies, 4000)
}

async function refreshHistory() {
  await loadHistory()
}

function scrollBottom() {
  nextTick(() => {
    if (msgBox.value) msgBox.value.scrollTop = msgBox.value.scrollHeight
  })
}

async function loadHistory() {
  try {
    const res = await fetchHistory({ consumerId: consumerId.value, sessionId: sessionId.value })
    if (res.code === 0) {
      const list = res.data.history_list || []
      messages.value = list.map((c) => ({
        role: 'user', content: c.query
      })).concat(list.map((c) => {
        // 历史里的员工回复（"客服小安：…"）用人工客服青色气泡展示（2026-09-17）
        const ans = c.answer || ''
        const isStaff = ans.includes('客服小安')
        const isTransferNote = ans.includes('已为您接入人工客服')
        return {
          role: isStaff ? 'staff' : 'ai',
          // 转接提示历史：本体留空，由绿色 TransferTip 展示，避免白泡重复接入话术（2026-09-17）
          content: isStaff ? ans.replace(/^客服小安：/, '') : (isTransferNote ? '' : ans),
          needHuman: c.confidence < 0.4 || isTransferNote,
          human: isTransferNote,
          transferTip: isTransferNote
        }
      }))
      // 会话已转人工：拉取已有客服回复并启动轮询（页面刷新后恢复人工模式）
      const last = list[list.length - 1]
      if (last && ((last.answer || '').includes('已为您接入人工客服') || (last.answer || '').includes('客服小安'))) {
        startPolling()
      }
      scrollBottom()
    }
  } catch (e) {
    // 历史加载失败不阻塞对话
  }
}

async function send() {
  const query = input.value.trim()
  if (!query || loading.value) return
  messages.value.push({ role: 'user', content: query })
  input.value = ''
  loading.value = true
  scrollBottom()
  try {
    const res = await sendChat({
      query,
      sessionId: sessionId.value,
      consumerId: consumerId.value
    })
    if (res.code === 0) {
      // 首次转人工：消息本体留空，由绿色 TransferTip 显示接入提示，避免与接入话术重复（2026-09-17）
      // 已有会话（answer 含"客服小安："）：不算首次转接，按人工客服青色气泡展示跟进话术
      const ans = res.data.answer || ''
      const firstTransfer = res.data.need_human && !humanMode.value && !ans.includes('客服小安')
      const isStaffReply = humanMode.value || ans.includes('已为您接入人工客服') || ans.includes('客服小安')
      const useStaff = !firstTransfer && isStaffReply
      // 人工模式下的客服"最近回复"由轮询拉取展示；此处不再 push，避免与轮询重复（2026-09-17）
      // 仅"正在为您跟进"轻提示即时显示（该条不在轮询 replies 中，不会重复）
      const skipPush = useStaff && humanMode.value && !ans.includes('正在为您跟进')
      if (!skipPush) {
        const content = firstTransfer
          ? ''
          : (useStaff ? ans.replace(/^客服小安：/, '') : ans)
        messages.value.push({
          role: useStaff ? 'staff' : 'ai',
          content,
          needHuman: res.data.need_human,
          human: isStaffReply,
          transferTip: firstTransfer
        })
      }
      // 已转人工：启动客服回复轮询（人工客服接入闭环）
      if (res.data.need_human) startPolling()
    } else {
      messages.value.push({ role: 'ai', content: `服务开小差了（${res.message}），请稍后再试` })
    }
  } catch (e) {
    messages.value.push({ role: 'ai', content: '网络异常，请稍后再试' })
  } finally {
    loading.value = false
    scrollBottom()
  }
}

onMounted(() => {
  localStorage.setItem('zhida_consumer_id', consumerId.value)
  localStorage.setItem('zhida_session_id', sessionId.value)
  loadHistory()
})

onUnmounted(stopPolling)
</script>

<style scoped>
.chat-window {
  position: fixed;
  right: 24px;
  bottom: 96px;
  width: 360px;
  height: 520px;
  background: #fff;
  border-radius: 12px;
  box-shadow: 0 12px 40px rgba(31, 45, 61, 0.18);
  display: flex;
  flex-direction: column;
  overflow: hidden;
  z-index: 50;
}

/* 标题栏 */
.chat-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 16px;
  height: 48px;
  background: linear-gradient(135deg, #1677ff, #4e9bff);
  color: #fff;
  flex-shrink: 0;
}
.chat-title { display: flex; align-items: center; gap: 8px; font-size: 15px; font-weight: 600; }
.title-icon { font-size: 18px; }
.header-actions { display: flex; gap: 14px; }
.header-btn {
  font-size: 13px;
  color: rgba(255, 255, 255, 0.92);
  cursor: pointer;
}
.header-btn:hover { color: #fff; text-decoration: underline; }

/* 消息区 */
.chat-body {
  flex: 1;
  overflow-y: auto;
  padding: 14px 14px 8px;
  background: #f7f9fc;
}
.greeting {
  background: #fff;
  border: 1px solid #e6e9f0;
  border-radius: 10px;
  border-top-left-radius: 4px;
  padding: 10px 14px;
  font-size: 13px;
  color: #3c4657;
  line-height: 1.7;
  margin-bottom: 12px;
}
.loading { color: #9aa3b5; font-size: 13px; padding-left: 38px; margin: 8px 0; }

/* 输入区 */
.chat-footer {
  flex-shrink: 0;
  border-top: 1px solid #eef0f5;
  background: #fff;
  padding: 10px 12px 8px;
}
.input-row { display: flex; gap: 10px; align-items: flex-end; }
.chat-textarea {
  flex: 1;
  border: 1px solid #d9e2ef;
  border-radius: 8px;
  padding: 8px 10px;
  font-size: 13px;
  line-height: 1.5;
  resize: none;
  outline: none;
  font-family: inherit;
  background: #fbfcfe;
}
.chat-textarea:focus { border-color: #1677ff; background: #fff; }
.input-side {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 6px;
}
.char-count { font-size: 11px; color: #9aa3b5; }
.send-btn {
  height: 32px;
  padding: 0 18px;
  border: none;
  border-radius: 8px;
  background: linear-gradient(135deg, #1677ff, #4e9bff);
  color: #fff;
  font-size: 13px;
  cursor: pointer;
}
.send-btn:disabled { background: #c6d4e8; cursor: not-allowed; }

.util-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 8px;
}
.util-label { font-size: 12px; color: #9aa3b5; }
.identity-select { width: 110px; }
.util-spacer { flex: 1; }
.util-refresh {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: #7a8699;
  cursor: pointer;
}
.util-refresh:hover { color: #1677ff; }
</style>
