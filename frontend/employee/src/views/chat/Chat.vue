<template>
  <div class="emp-page">
    <!-- 顶栏 -->
    <header class="emp-header">
      <div class="left">
        <span class="logo-icon"></span>
        <span class="logo">网上购物商城</span>
        <span class="sub">客服工作台 · {{ userRole }}</span>
      </div>
      <div class="right">
        <router-link v-if="isAdmin" to="/admin/dashboard" class="admin-link">管理后台</router-link>
        <el-tag size="small" :type="isAdmin ? 'danger' : 'primary'">{{ username }}</el-tag>
        <el-button size="small" text @click="doLogout">退出</el-button>
      </div>
    </header>

    <div class="emp-body">
      <!-- 侧边栏：历史会话 / 转人工会话 切换（转人工 = 消费者接入的人工客服会话） -->
      <aside class="history">
        <div class="h-tabs">
          <div class="h-tab" :class="{ on: panel === 'history' }" @click="switchPanel('history')">
            历史会话
          </div>
          <div class="h-tab" :class="{ on: panel === 'human' }" @click="switchPanel('human')">
            人工会话
            <span v-if="humanList.length" class="badge">{{ humanList.length }}</span>
          </div>
        </div>

        <!-- 历史会话列表 -->
        <template v-if="panel === 'history'">
          <div v-if="history.length === 0" class="h-empty">暂无记录</div>
          <div v-for="(h, i) in history" :key="h.chat_id" class="h-item" @click="applyHistory(i)">
            <div class="h-q">{{ h.query }}</div>
            <div class="h-meta">{{ h.created_at }} · {{ h.confidence.toFixed(2) }}</div>
          </div>
        </template>

        <!-- 转人工会话列表 -->
        <template v-else>
          <div v-if="humanList.length === 0" class="h-empty">暂无转人工会话</div>
          <div v-for="s in humanList" :key="s.session_id"
               class="h-item" :class="{ on: activeSession === s.session_id }"
               @click="openHumanSession(s)">
            <div class="h-q">{{ s.consumer_name || s.consumer_id }} · {{ s.status === 'serving' ? '服务中' : '待接入' }}</div>
            <div class="h-meta">{{ s.last_message }}（{{ s.message_count }} 条）</div>
          </div>
        </template>
      </aside>

      <!-- 对话区 -->
      <main ref="msgBox" class="msg-area">
        <div v-if="messages.length === 0" class="empty-tip">
          <template v-if="panel === 'human' && activeSession">
            <p>正在服务消费者「{{ activeSession }}」</p>
            <p class="muted">下方输入框回复将直接发送给消费者（人工客服接入）</p>
          </template>
          <template v-else>
            <p>您好，我是员工端知识助手</p>
            <p class="muted">支持：售后纠纷 / 运营规则 / 新人培训，回答附引用来源与置信度</p>
          </template>
        </div>
        <template v-for="(m, i) in messages" :key="i">
          <!-- 人工会话消息 -->
          <template v-if="panel === 'human'">
            <MessageBubble :content="m.content" :role="m.role" />
          </template>
          <!-- 历史/AI 会话消息 -->
          <template v-else>
            <MessageBubble :content="m.query" role="user" />
            <!-- 2026-09-18d：发送时先上屏用户消息（answer 为空不渲染 AI 气泡），AI 返回后填充 -->
            <MessageBubble v-if="m.answer" :content="m.answer" role="ai">
              <template #extra>
                <CitationCard v-if="m.reference_list && m.reference_list.length" :references="m.reference_list" />
                <ConfidenceTag :confidence="m.confidence" />
                <FeedbackButtons :chat-id="m.chat_id" :disabled="m.fromHistory" />
              </template>
            </MessageBubble>
          </template>
        </template>
        <div v-if="loading" class="loading">输出中…</div>
      </main>
    </div>

    <!-- 输入区 -->
    <footer class="emp-input">
      <el-input v-model="input" type="textarea" :rows="2" resize="none"
                :placeholder="inputPlaceholder"
                :disabled="loading" @keydown.enter.exact.prevent="send" />
      <el-button v-if="panel === 'human' && activeSession" type="danger" plain
                 :disabled="loading" @click="endHuman">结束对话</el-button>
      <el-button type="primary" :loading="loading" :disabled="!input.trim()" @click="send">
        {{ panel === 'human' && activeSession ? '回复消费者' : '发送' }}
      </el-button>
    </footer>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import MessageBubble from '../../components/MessageBubble.vue'
import CitationCard from '../../components/CitationCard.vue'
import ConfidenceTag from '../../components/ConfidenceTag.vue'
import FeedbackButtons from '../../components/FeedbackButtons.vue'
import { fetchHistory, sendChat, fetchHumanSessions, fetchHumanSession, sendHumanReply, endHumanSession, chatStream } from '../../api/chat'
import { logout } from '../../api/auth'

const router = useRouter()
const username = ref(localStorage.getItem('zhida_username') || '员工')
const userRole = ref(localStorage.getItem('zhida_user_role') || '客服')
const isAdmin = computed(() => userRole.value === '管理员')
const sessionId = ref(localStorage.getItem('zhida_emp_session') || ('e_' + Date.now().toString(36)))

const messages = ref([])
const history = ref([])
const input = ref('')
const loading = ref(false)
const msgBox = ref(null)

// 转人工会话（人工客服工作台）
const panel = ref('history') // history / human
const humanList = ref([])
const activeSession = ref('')
let humanTimer = null

const inputPlaceholder = computed(() =>
  panel.value === 'human' && activeSession.value
    ? '回复消费者（发送后消费者端可实时看到）'
    : '请输入问题，回车发送（例如：客户收到商品破损怎么赔付）'
)

function scrollBottom() {
  nextTick(() => { if (msgBox.value) msgBox.value.scrollTop = msgBox.value.scrollHeight })
}

function switchPanel(p) {
  panel.value = p
  messages.value = []
  activeSession.value = ''
  if (p === 'human') refreshHumanList()
}

async function loadHistory() {
  try {
    // 只请求当前登录员工本人的历史；后端以 token 为准，忽略任意 userId（防互访）
    const res = await fetchHistory({ userId: localStorage.getItem('zhida_username') || '', sessionId: '' })
    if (res.code === 0) history.value = res.data.history_list || []
  } catch (e) { /* 忽略 */ }
}

// 点击历史：把该条记录放入对话区（仅供查看，反馈按钮禁用）
function applyHistory(i) {
  const h = history.value[i]
  if (!h) return
  messages.value = [{
    query: h.query, answer: h.answer, confidence: h.confidence,
    reference_list: h.reference_list || [], chat_id: h.chat_id, fromHistory: true
  }]
  scrollBottom()
}

// ---------- 转人工会话 ----------
async function refreshHumanList() {
  try {
    const res = await fetchHumanSessions()
    if (res.code === 0) humanList.value = res.data.items || []
  } catch (e) { /* 忽略 */ }
}

async function openHumanSession(s) {
  activeSession.value = s.session_id
  await refreshOpenHuman()
}

// 轮询当前打开的人工会话消息（消费者新消息实时可见；全量重渲染防漏消息，2026-09-17）
async function refreshOpenHuman() {
  if (!activeSession.value) return
  try {
    const res = await fetchHumanSession(activeSession.value)
    if (res.code === 0) {
      messages.value = (res.data.messages || []).map((m) => ({
        role: m.from === 'consumer' ? 'consumer' : 'staff',
        content: m.text,
        ts: m.ts
      }))
      scrollBottom()
    }
  } catch (e) { /* 忽略 */ }
}

async function sendHumanReplyText() {
  const text = input.value.trim()
  if (!text || !activeSession.value) return
  loading.value = true
  try {
    const res = await sendHumanReply({ sessionId: activeSession.value, text })
    if (res.code === 0) {
      messages.value.push({ role: 'staff', content: text })
      input.value = ''
      refreshHumanList()
      scrollBottom()
    }
  } catch (e) { /* 拦截器已提示 */ } finally {
    loading.value = false
  }
}

// 结束对话（2026-09-17）：结束当前人工会话，会话从工作台移除，消费者回到 AI 通道
async function endHuman() {
  if (!activeSession.value) return
  try {
    await endHumanSession({ sessionId: activeSession.value })
  } catch (e) { /* 拦截器已提示 */ }
  messages.value = []
  activeSession.value = ''
  refreshHumanList()
}

// ---------- 发送 ----------
async function send() {
  const query = input.value.trim()
  if (!query || loading.value) return
  // 人工会话面板：走员工回复消费者
  if (panel.value === 'human' && activeSession.value) {
    await sendHumanReplyText()
    return
  }
  loading.value = true
  input.value = ''
  // 2026-09-18d：先即时上屏用户消息（不等 AI 生成），AI 返回后填充 answer/引用/置信度
  messages.value.push({
    query, answer: '', confidence: 0, reference_list: [], tools_called: [],
    chat_id: 0, fromHistory: false, pending: true
  })
  scrollBottom()
  let doneState = null
  try {
    // 2026-09-20：流式 SSE（契约 docs/stream-contract.md）——token 逐字填充 answer
    await chatStream(
      { query, user_role: userRole.value, session_id: sessionId.value },
      (evt) => {
        const last = messages.value[messages.value.length - 1]
        if (!last || !last.pending || last.query !== query) return
        if (evt.type === 'token') {
          last.answer += evt.content
          if (loading.value) loading.value = false // 首 token 后隐藏"输出中…"
          scrollBottom()
        } else if (evt.type === 'done') {
          doneState = evt.state || {}
          const st = doneState
          last.answer = last.answer || st.answer || ''
          last.confidence = st.confidence ?? 0
          last.reference_list = st.reference_list || []
          last.tools_called = st.tools_called || []
          last.chat_id = st.chat_id || 0
          last.pending = false
        } else if (evt.type === 'error') {
          if (!last.answer) last.answer = `（服务开小差了：${evt.message || evt.code || ''}）`
          last.pending = false
        }
      }
    )
    // done/error 后刷新历史（服务端已落库）
    if (doneState) loadHistory()
  } catch (e) {
    // 1003 无权限等错误已由拦截器提示；此处补一条错误气泡便于演示
    if (e && e.code === 1003) {
      messages.value.push({ query, answer: '（无权限访问相关内容，已记录审计日志）', confidence: 0, reference_list: [], chat_id: 0, fromHistory: true })
    } else {
      // 请求失败：把 pending 占位补成错误提示，避免只显示用户消息无回应
      const last = messages.value[messages.value.length - 1]
      if (last && last.pending && last.query === query) {
        last.answer = '（服务开小差了，请稍后再试）'
        last.pending = false
      }
    }
  } finally {
    loading.value = false
    scrollBottom()
  }
}

async function doLogout() {
  try { await logout() } catch (e) { /* 忽略 */ }
  localStorage.removeItem('zhida_token')
  localStorage.removeItem('zhida_user_role')
  localStorage.removeItem('zhida_username')
  router.replace('/login')
}

onMounted(() => {
  localStorage.setItem('zhida_emp_session', sessionId.value)
  loadHistory()
  // 人工会话列表 5 秒轮询（新转人工会话及时出现；已打开会话同步消费者新消息）
  humanTimer = setInterval(() => {
    if (panel.value === 'human') {
      refreshHumanList()
      refreshOpenHuman()
    }
  }, 5000)
})

onUnmounted(() => { if (humanTimer) clearInterval(humanTimer) })
</script>

<style scoped>
.emp-page { height: 100vh; display: flex; flex-direction: column; background: #f5f6fa; }
.emp-header {
  display: flex; align-items: center; justify-content: space-between;
  padding: 0 20px; height: 56px; background: #fff; border-bottom: 1px solid #eef0f5;
}
.left { display: flex; align-items: center; gap: 10px; }
.logo-icon {
  width: 26px; height: 26px; border-radius: 8px;
  background: linear-gradient(135deg, #1677ff, #4e9bff);
  position: relative; flex-shrink: 0;
}
.logo-icon::after {
  content: '';
  position: absolute; left: 7px; top: 7px;
  width: 12px; height: 12px; border-radius: 50%;
  border: 2px solid #fff;
}
.logo { font-size: 18px; font-weight: 700; color: #1f2d3d; }
.sub { font-size: 13px; color: #8a93a6; }
.right { display: flex; align-items: center; gap: 12px; }
.admin-link { font-size: 13px; color: #1677ff; }
.emp-body { flex: 1; display: flex; min-height: 0; }
.history {
  width: 260px; flex-shrink: 0; background: #fff; border-right: 1px solid #eef0f5;
  overflow-y: auto; padding: 12px;
}
.h-tabs { display: flex; gap: 6px; margin-bottom: 10px; }
.h-tab {
  flex: 1; text-align: center; font-size: 13px; color: #8a93a6;
  padding: 6px 0; border-radius: 6px; cursor: pointer; background: #f5f6fa;
  position: relative;
}
.h-tab.on { background: #1677ff; color: #fff; font-weight: 600; }
.badge {
  position: absolute; top: -4px; right: 6px;
  min-width: 16px; height: 16px; line-height: 16px; border-radius: 8px;
  background: #ff4d4f; color: #fff; font-size: 11px; padding: 0 4px;
}
.h-empty { font-size: 13px; color: #c0c6d4; text-align: center; margin-top: 30px; }
.h-item { padding: 10px; border-radius: 8px; cursor: pointer; margin-bottom: 6px; }
.h-item:hover { background: #f0f6ff; }
.h-item.on { background: #e6f4ff; }
.h-q { font-size: 13px; color: #333; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.h-meta { font-size: 12px; color: #9aa3b5; margin-top: 4px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.msg-area { flex: 1; overflow-y: auto; padding: 16px 24px; }
.empty-tip { text-align: center; margin-top: 80px; color: #333; font-size: 15px; }
.empty-tip .muted { color: #9aa3b5; font-size: 13px; margin-top: 8px; }
.loading { color: #9aa3b5; font-size: 13px; padding-left: 46px; }
.emp-input { display: flex; gap: 10px; padding: 12px 20px; background: #fff; border-top: 1px solid #eef0f5; align-items: flex-end; }
.emp-input .el-textarea { flex: 1; }
</style>
