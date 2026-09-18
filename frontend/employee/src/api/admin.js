import http from './request'

// 管理后台 API 封装（SDD 5.2.4 / 5.2.5 / 5.2.6 / 5.2.7）

// ---- 知识库管理 ----
export function uploadDoc(formData) {
  return http.post('/admin/knowledge/upload', formData)
}
export function updateDoc(docId, formData) {
  // axios 对 FormData 自动设置 multipart
  formData.append('doc_id', docId)
  return http.put('/admin/knowledge/update', formData)
}
export function invalidateDoc(docId) {
  return http.put('/admin/knowledge/invalidate', { doc_id: docId })
}
export function listDocs(page = 1, size = 20) {
  return http.get('/admin/knowledge/list', { params: { page, size } })
}

// ---- 权限管理 ----
export function listRoles() {
  return http.get('/admin/role/list')
}
export function updateRole(roleId, allowedResources) {
  return http.put('/admin/role/update', { role_id: roleId, allowed_resources: allowedResources })
}

// ---- 后台统计 ----
export function statsOverview(dateRange = '7d') {
  return http.get('/admin/stats/overview', { params: { date_range: dateRange } })
}
export function statsTopQuestions(topN = 10) {
  return http.get('/admin/stats/top_questions', { params: { top_n: topN } })
}
export function statsToolUsage() {
  return http.get('/admin/stats/tool_usage')
}

// ---- 日志查询 ----
export function fetchLogs({ page = 1, size = 20, filters = '' } = {}) {
  return http.get('/admin/logs', { params: { page, size, filters } })
}

// ---- 反馈 ----
export function submitFeedback(data) {
  return http.post('/feedback/submit', data)
}
export function listFeedback(page = 1, size = 20) {
  return http.get('/feedback/list', { params: { page, size } })
}
