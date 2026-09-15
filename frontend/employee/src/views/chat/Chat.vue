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
      <!-- 历史会话侧边栏（SDD 3.1.2 页面元素） -->
      <aside class="history">
        <div class="h-title">历史会话</div>
        <div v-if="history.length === 0" class="h-empty">暂无记录</div>
        <div v-for="(h, i) in history" :key="h.chat_id" class="h-item" @click="applyHistory(i)">
          <div class="h-q">{{ h.query }}</div>
          <div class="h-meta">{{ h.created_at }} · {{ h.confidence.toFixed(2) }}</div>
        </div>
      </aside>

      <!-- 对话区 -->
      <main ref="msgBox" class="msg-area">
        <div v-if="messages.length === 0" class="empty-tip">
          <p>您好，我是员工端知识助手</p>
          <p class="muted">支持：售后纠纷 / 运营规则 / 新人培训，回答附引用来源与置信度</p>
        </div>
        <template v-for="(m, i) in messages" :key="i">
          <MessageBubble :content="m.query" role="user" />
          <MessageBubble :content="m.answer" role="ai">
            <template #extra>
              <CitationCard v-if="m.reference_list && m.reference_list.length" :references="m.reference_list" />
              <ConfidenceTag :confidence="m.confidence" />
              <FeedbackButtons :chat-id="m.chat_id" :disabled="m.fromHistory" />
            </template>
          </MessageBubble>
        </template>
        <div v-if="loading" class="loading">AI 正在检索并生成回答…</div>
      </main>
    </div>

    <!-- 输入区 -->
    <footer class="emp-input">
      <el-input v-model="input" type="textarea" :rows="2" resize="none"
                placeholder="请输入问题，回车发送（例如：客户收到商品破损怎么赔付）"
                :disabled="loading" @keydown.enter.exact.prevent="send" />
      <el-button type="primary" :loading="loading" :disabled="!input.trim()" @click="send">发送</el-button>
    </footer>
  </div>
</template>

<script setup>
import { computed, nextTick, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import MessageBubble from '../../components/MessageBubble.vue'
import CitationCard from '../../components/CitationCard.vue'
import ConfidenceTag from '../../components/ConfidenceTag.vue'
import FeedbackButtons from '../../components/FeedbackButtons.vue'
import { fetchHistory, sendChat } from '../../api/chat'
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

function scrollBottom() {
  nextTick(() => { if (msgBox.value) msgBox.value.scrollTop = msgBox.value.scrollHeight })
}

async function loadHistory() {
  try {
    const res = await fetchHistory({ userId: '', sessionId: '' })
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

async function send() {
  const query = input.value.trim()
  if (!query || loading.value) return
  loading.value = true
  input.value = ''
  try {
    const res = await sendChat({ query, userRole: userRole.value, sessionId: sessionId.value })
    if (res.code === 0) {
      messages.value.push({
        query, answer: res.data.answer, confidence: res.data.confidence,
        reference_list: res.data.reference_list || [], tools_called: res.data.tools_called || [],
        chat_id: res.data.chat_id, fromHistory: false
      })
      loadHistory()
    }
  } catch (e) {
    // 1003 无权限等错误已由拦截器提示；此处补一条错误气泡便于演示
    if (e && e.code === 1003) {
      messages.value.push({ query, answer: '（无权限访问相关内容，已记录审计日志）', confidence: 0, reference_list: [], chat_id: 0, fromHistory: true })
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
})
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
  width: 240px; flex-shrink: 0; background: #fff; border-right: 1px solid #eef0f5;
  overflow-y: auto; padding: 12px;
}
.h-title { font-size: 13px; color: #8a93a6; margin-bottom: 10px; padding-left: 4px; }
.h-empty { font-size: 13px; color: #c0c6d4; text-align: center; margin-top: 30px; }
.h-item { padding: 10px; border-radius: 8px; cursor: pointer; margin-bottom: 6px; }
.h-item:hover { background: #f0f6ff; }
.h-q { font-size: 13px; color: #333; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.h-meta { font-size: 12px; color: #9aa3b5; margin-top: 4px; }
.msg-area { flex: 1; overflow-y: auto; padding: 16px 24px; }
.empty-tip { text-align: center; margin-top: 80px; color: #333; font-size: 15px; }
.empty-tip .muted { color: #9aa3b5; font-size: 13px; margin-top: 8px; }
.loading { color: #9aa3b5; font-size: 13px; padding-left: 46px; }
.emp-input { display: flex; gap: 10px; padding: 12px 20px; background: #fff; border-top: 1px solid #eef0f5; align-items: flex-end; }
.emp-input .el-textarea { flex: 1; }
</style>
