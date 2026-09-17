<template>
  <div class="chat-page">
    <!-- 顶栏 -->
    <header class="chat-header">
      <div class="title">
        <span class="logo">知答</span>
        <span class="sub">AI 客服 · 消费者端</span>
      </div>
      <div class="identity">
        <span class="label">消费者ID</span>
        <el-select v-model="consumerId" size="small" style="width: 130px" @change="resetSession">
          <el-option label="cons_001" value="cons_001" />
          <el-option label="cons_002" value="cons_002" />
          <el-option label="cons_003" value="cons_003" />
        </el-select>
      </div>
    </header>

    <!-- 消息区 -->
    <main ref="msgBox" class="msg-area">
      <div v-if="messages.length === 0" class="empty-tip">
        <p>您好，我是知答 AI 客服～</p>
        <p class="muted">可以问我：尺码咨询、物流查询、退换货、价保、优惠券问题</p>
      </div>
      <template v-for="(m, i) in messages" :key="i">
        <MessageBubble :content="m.content" :role="m.role" />
        <TransferTip v-if="m.needHuman && m.transferTip" :done="m.human" />
      </template>
      <div v-if="loading" class="loading">AI 正在思考…</div>
    </main>

    <!-- 输入区 -->
    <footer class="chat-input">
      <el-input
        v-model="input"
        type="textarea"
        :rows="2"
        resize="none"
        placeholder="请输入您的问题，回车发送"
        :disabled="loading"
        @keydown.enter.exact.prevent="send"
      />
      <el-button type="primary" :loading="loading" :disabled="!input.trim()" @click="send">
        发送
      </el-button>
    </footer>
  </div>
</template>

<script setup>
import { nextTick, onMounted, onUnmounted, ref } from 'vue'
import MessageBubble from '../components/MessageBubble.vue'
import TransferTip from '../components/TransferTip.vue'
import { fetchHistory, sendChat, fetchHumanReplies } from '../api/chat'

// 会话标识（Demo：localStorage 固定一个 session；消费者身份可切换）
const consumerId = ref(localStorage.getItem('zhida_consumer_id') || 'cons_001')
const sessionId = ref(localStorage.getItem('zhida_session_id') || ('sess_' + Date.now().toString(36)))

const messages = ref([])
const input = ref('')
const loading = ref(false)
const msgBox = ref(null)
const humanMode = ref(false) // 是否已转人工（启动客服回复轮询）
let pollTimer = null

function resetSession() {
  sessionId.value = 'sess_' + Date.now().toString(36)
  localStorage.setItem('zhida_consumer_id', consumerId.value)
  localStorage.setItem('zhida_session_id', sessionId.value)
  humanMode.value = false
  stopPolling()
  loadHistory()
}

function scrollBottom() {
  nextTick(() => {
    if (msgBox.value) msgBox.value.scrollTop = msgBox.value.scrollHeight
  })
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

async function loadHistory() {
  try {
    const res = await fetchHistory({ consumerId: consumerId.value, sessionId: '' })
    if (res.code === 0) {
      const list = res.data.history_list || []
      messages.value = list.map((c) => ({
        role: 'user', content: c.query
      })).concat(list.map((c) => ({
        role: 'ai', content: c.answer, needHuman: c.confidence < 0.4,
        human: (c.answer || '').includes('已为您接入人工客服')
      })))
      // 会话已转人工：拉取已有客服回复并启动轮询（页面刷新后恢复人工模式）
      const last = list[list.length - 1]
      if (last && (last.answer || '').includes('已为您接入人工客服')) {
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
      // 首次转人工：保留 AI 接入话术 + 绿色接入提示条；
      // 转人工后（humanMode）：客服跟进话术用「人工客服」青色气泡展示（去"客服小安："前缀）
      const firstTransfer = res.data.need_human && !humanMode.value
      const isStaffReply = humanMode.value || (res.data.answer || '').includes('已为您接入人工客服')
      const useStaff = !firstTransfer && isStaffReply
      messages.value.push({
        role: useStaff ? 'staff' : 'ai',
        content: useStaff ? (res.data.answer || '').replace(/^客服小安：/, '') : res.data.answer,
        needHuman: res.data.need_human,
        human: isStaffReply,
        transferTip: firstTransfer
      })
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
.chat-page {
  height: 100vh;
  display: flex;
  flex-direction: column;
  background: #f5f7fb;
}
.chat-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 20px;
  height: 56px;
  background: #fff;
  border-bottom: 1px solid #e6e9f0;
}
.title { display: flex; align-items: baseline; gap: 10px; }
.logo { font-size: 18px; font-weight: 700; color: #4e7cff; }
.sub { font-size: 13px; color: #8a93a6; }
.identity { display: flex; align-items: center; gap: 8px; }
.label { font-size: 13px; color: #8a93a6; }
.msg-area {
  flex: 1;
  overflow-y: auto;
  padding: 16px 20px;
}
.empty-tip {
  text-align: center;
  margin-top: 80px;
  color: #333;
  font-size: 15px;
}
.empty-tip .muted { color: #9aa3b5; font-size: 13px; margin-top: 8px; }
.loading { color: #9aa3b5; font-size: 13px; padding-left: 46px; }
.chat-input {
  display: flex;
  gap: 10px;
  padding: 12px 20px;
  background: #fff;
  border-top: 1px solid #e6e9f0;
  align-items: flex-end;
}
.chat-input .el-textarea { flex: 1; }
</style>
