import http from './request'

// 员工端问答 API 封装（SDD 5.2.3）
export function sendChat({ query, userRole, sessionId }) {
  return http.post('/employee/chat', {
    query,
    user_role: userRole,
    session_id: sessionId
  })
}

export function fetchHistory({ userId, sessionId }) {
  return http.get('/employee/history', {
    params: { user_id: userId, session_id: sessionId }
  })
}
