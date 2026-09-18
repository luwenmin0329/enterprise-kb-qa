import axios from 'axios'
import { ElMessage } from 'element-plus'

// 统一请求封装（SDD 3.1.4：每次请求携带 token；统一返回格式 {code, message, data, trace_id}）
const http = axios.create({
  baseURL: '/api',
  timeout: 30000 // 客户端超时建议30秒（SDD 5.4）
})

// 请求拦截：自动携带 token
http.interceptors.request.use((config) => {
  const token = localStorage.getItem('zhida_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// 响应拦截：code=0 成功直接返回 body；错误统一提示并处理未登录
http.interceptors.response.use(
  (res) => {
    const body = res.data
    if (body.code === 0) return body
    if (body.code === 1002) {
      // 未登录：清空并回登录页（SDD 5.3：1002 未登录 → 重新登录）
      localStorage.removeItem('zhida_token')
      localStorage.removeItem('zhida_user_role')
      localStorage.removeItem('zhida_username')
      if (!location.pathname.endsWith('/login')) {
        location.href = '/login'
      }
    } else {
      ElMessage.error(body.message || '请求失败')
    }
    return Promise.reject(body)
  },
  (err) => {
    ElMessage.error('网络异常，请稍后再试')
    return Promise.reject(err)
  }
)

export default http
