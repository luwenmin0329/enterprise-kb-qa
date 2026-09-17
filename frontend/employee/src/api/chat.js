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

// ---------- 转人工会话（人工客服工作台，2026-09-16） ----------
export function fetchHumanSessions() {
  return http.get('/employee/human-sessions')
}

export function fetchHumanSession(sessionId) {
  return http.get('/employee/human-session', { params: { session_id: sessionId } })
}

export function sendHumanReply({ sessionId, text }) {
  return http.post('/employee/human-reply', { session_id: sessionId, text })
}

// 结束人工会话（2026-09-17：客服工作台"结束对话"）
export function endHumanSession({ sessionId }) {
  return http.post('/employee/human-end', { session_id: sessionId })
}
