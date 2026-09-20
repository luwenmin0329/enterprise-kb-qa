<template>
  <div v-show="props.visible" class="chat-window" :style="{ left: winPos.x + 'px', top: winPos.y + 'px' }">
    <!-- 标题栏（按住可拖动整个对话窗，2026-09-18b） -->
    <div class="chat-header" @pointerdown="onHeaderDown">
      <div class="chat-title">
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

      <div v-if="loading" class="loading">输出中…</div>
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
        <span class="util-label">当前身份：{{ consumerId }}</span>
        <span class="util-spacer"></span>
        <!-- 2026-09-18：消费者也可主动结束转人工对话（与员工端"结束对话"对称） -->
        <span v-if="humanMode" class="util-end" @click="endHuman">结束对话</span>
        <span class="util-refresh" @click="refreshHistory">
          <el-icon><Refresh /></el-icon>刷新
        </span>
      </div>
    </div>
  </div>
</template>

<script setup>
// AI 智能客服对话窗（消费者端）：参照「网上购物商城」AI 客服弹窗样式
import { nextTick, onMounted, onUnmounted, reactive, ref } from 'vue'
import { Refresh } from '@element-plus/icons-vue'
import MessageBubble from './MessageBubble.vue'
import TransferTip from './TransferTip.vue'
import { fetchHistory, sendChat, fetchHumanReplies, endHumanSession, chatStream } from '../api/chat'

const props = defineProps({
  visible: { type: Boolean, default: false }
})
const emit = defineEmits(['update:visible'])

// 会话标识：身份固定为登录态（zhida_consumer_id，登录时写入），不可手动切换（2026-09-18 移除身份下拉）
const consumerId = ref(localStorage.getItem('zhida_consumer_id') || 'cons_001')
const sessionId = ref(localStorage.getItem('zhida_session_id') || ('sess_' + Date.now().toString(36)))

const messages = ref([])
const input = ref('')
const loading = ref(false)
const msgBox = ref(null)

// 对话窗位置：可拖拽移动（标题栏按住拖动），持久化 localStorage（2026-09-18b）
const WIN_W = 360
const WIN_H = 520
const savedWin = (() => {
  try { return JSON.parse(localStorage.getItem('zhida_win_pos') || 'null') } catch (e) { return null }
})()
const winPos = reactive({
  x: savedWin && Number.isFinite(savedWin.x) ? savedWin.x : window.innerWidth - WIN_W - 24,
  y: savedWin && Number.isFinite(savedWin.y) ? savedWin.y : window.innerHeight - WIN_H - 96
})
let winDragging = false
let winMoved = false
let winStartX = 0
let winStartY = 0
let winStartPos = { x: 0, y: 0 }

function clampWin(v, max) {
  return Math.min(Math.max(0, v), max)
}

// 标题栏按下：按钮区（清空/刷新/关闭）不触发拖拽
function onHeaderDown(e) {
  if (e.target.closest('.header-btn')) return
  winDragging = true
  winMoved = false
  winStartX = e.clientX
  winStartY = e.clientY
  winStartPos = { x: winPos.x, y: winPos.y }
  window.addEventListener('pointermove', onWinMove)
  window.addEventListener('pointerup', onWinUp)
}

function onWinMove(e) {
  if (!winDragging) return
  const dx = e.clientX - winStartX
  const dy = e.clientY - winStartY
  if (!winMoved && Math.abs(dx) + Math.abs(dy) > 5) winMoved = true
  if (winMoved) {
    winPos.x = clampWin(winStartPos.x + dx, window.innerWidth - WIN_W)
    winPos.y = clampWin(winStartPos.y + dy, window.innerHeight - 60)
  }
}

function onWinUp() {
  winDragging = false
  window.removeEventListener('pointermove', onWinMove)
  window.removeEventListener('pointerup', onWinUp)
  if (winMoved) localStorage.setItem('zhida_win_pos', JSON.stringify({ x: winPos.x, y: winPos.y }))
}

// 转人工：人工客服接入后轮询员工端回复（2026-09-16）
const humanMode = ref(false)
let pollTimer = null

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

// 消费者主动结束人工会话（2026-09-18）：停止轮询、回到 AI 问答
async function endHuman() {
  try {
    const res = await endHumanSession({ sessionId: sessionId.value, consumerId: consumerId.value })
    if (res.code === 0) {
      stopPolling()
      humanMode.value = false
      messages.value.push({ role: 'ai', content: '对话已结束，感谢您的咨询。如需继续服务，请直接发送新消息～' })
      scrollBottom()
    }
  } catch (e) { /* 结束失败忽略 */ }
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
      // 2026-09-18c 修复：历史消息按「一问一答」交替排列（此前把所有 user 排前、所有 ai 排后，刷新后对话顺序错乱）
      const msgs = []
      for (const c of list) {
        msgs.push({ role: 'user', content: c.query })
        // 历史里的员工回复（"客服小安：…"）用人工客服青色气泡展示（2026-09-17）
        const ans = c.answer || ''
        const isStaff = ans.includes('客服小安')
        const isTransferNote = ans.includes('已为您接入人工客服')
        msgs.push({
          role: isStaff ? 'staff' : 'ai',
          // 转接提示历史：本体留空，由绿色 TransferTip 展示，避免白泡重复接入话术（2026-09-17）
          content: isStaff ? ans.replace(/^客服小安：/, '') : (isTransferNote ? '' : ans),
          needHuman: c.confidence < 0.4 || isTransferNote,
          human: isTransferNote,
          transferTip: isTransferNote
        })
      }
      messages.value = msgs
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
  // 流式 AI 气泡：token 逐字填充（2026-09-20，契约 docs/stream-contract.md）
  const aiMsg = { role: 'ai', content: '', needHuman: false, human: false, transferTip: false }
  messages.value.push(aiMsg)
  scrollBottom()
  try {
    await chatStream(
      { query, sessionId: sessionId.value, consumerId: consumerId.value },
      (evt) => {
        if (evt.type === 'token') {
          aiMsg.content += evt.content
          if (loading.value) loading.value = false // 首个 token 后隐藏"输出中…"
          scrollBottom()
        } else if (evt.type === 'done') {
          const st = evt.state || {}
          const ans = aiMsg.content || st.answer || ''
          // 2026-09-18 修复沿用：仅「真转人工」才走转人工提示与轮询；低置信兜底正常展示。
          // 2026-09-20 补充：流式路由 done.state.transferred 为真转人工标记
          //（Agent 话术不固定，不能只靠话术匹配判断）
          const isRealTransfer = (st.transferred === true) || ans.includes('已为您接入人工客服') || ans.includes('正在为您跟进')
          const firstTransfer = isRealTransfer && !humanMode.value
          if (firstTransfer) {
            // 接入话术本体留空，由绿色 TransferTip 展示
            aiMsg.content = ''
            aiMsg.needHuman = true
            aiMsg.human = true
            aiMsg.transferTip = true
            startPolling()
          } else if (st.need_human && !isRealTransfer) {
            aiMsg.needHuman = true // 低置信兜底（展示引导话术）
          }
          // 人工模式下的客服"最近回复"由轮询拉取展示，此处不再 push（避免重复）
        } else if (evt.type === 'error') {
          if (!aiMsg.content) aiMsg.content = `服务开小差了（${evt.message || evt.code || ''}），请稍后再试`
        }
      }
    )
  } catch (e) {
    if (!aiMsg.content) aiMsg.content = '网络异常，请稍后再试'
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
  cursor: grab;
  user-select: none;
}
.chat-header:active { cursor: grabbing; }
.chat-title { display: flex; align-items: center; gap: 8px; font-size: 15px; font-weight: 600; }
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
.util-spacer { flex: 1; }
.util-end {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: #e64a3d;
  cursor: pointer;
  font-weight: 600;
}
.util-end:hover { color: #c93a2e; }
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
