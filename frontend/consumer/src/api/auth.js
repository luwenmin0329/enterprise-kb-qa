import axios from 'axios'

// 消费者端鉴权 API 封装（对接后端 src/api/routes/auth.py）
// 统一返回格式 {code, message, data, trace_id}，code=0 表示成功（SDD 5.2）
// 注意：token 使用「消费者端独立 key」，与员工端（zhida_token）区分，
// 避免同一浏览器同时打开两端时互相覆盖登录态。
const http = axios.create({
  baseURL: '/api',
  timeout: 30000 // 客户端超时建议30秒（SDD 5.4）
})

// ---------- 登录态本地存储（独立 key，前缀 zhida_consumer_） ----------
const TOKEN_KEY = 'zhida_consumer_token'
const ROLE_KEY = 'zhida_consumer_role'
const NAME_KEY = 'zhida_consumer_name'
const CONSUMER_ID_KEY = 'zhida_consumer_id'

/** 登录：账号 + 密码 → 保存 token/角色/用户名 */
export async function login(username, password) {
  const res = await http.post('/auth/login', { username, password })
  saveLogin(res.data.data)
  return res.data.data
}

/** 注册：设置账号 + 密码（≥6位）→ 后端直接签发 token，注册即登录 */
export async function register(username, password) {
  const res = await http.post('/auth/register', { username, password })
  saveLogin(res.data.data)
  return res.data.data
}

/** 登出：调后端（无状态 JWT 仅返回成功）+ 清本地登录态 */
export async function logout() {
  try {
    await http.post('/auth/logout', {})
  } catch (e) { /* 忽略网络异常，本地照常登出 */ }
  clearLogin()
}

/** 保存登录态到 localStorage */
function saveLogin(data) {
  localStorage.setItem(TOKEN_KEY, data.token || '')
  localStorage.setItem(ROLE_KEY, data.user_role || '')
  localStorage.setItem(NAME_KEY, data.username || '')
  // 2026-09-18 修复：登录响应已含 consumer_id，登录后聊天窗 AI 客服身份与当前账号联动
  // （此前该 key 只有演示下拉切换会写，导致残留旧身份 cons_003 被长期使用）
  if (data.consumer_id) localStorage.setItem(CONSUMER_ID_KEY, data.consumer_id)
}

/** 清空本地登录态 */
export function clearLogin() {
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(ROLE_KEY)
  localStorage.removeItem(NAME_KEY)
  localStorage.removeItem(CONSUMER_ID_KEY)
}

/** 是否已登录（有 token 即视为已登录） */
export function isLoggedIn() {
  return !!localStorage.getItem(TOKEN_KEY)
}

/** 当前登录用户名（未登录返回空串） */
export function getLoginUsername() {
  return localStorage.getItem(NAME_KEY) || ''
}
