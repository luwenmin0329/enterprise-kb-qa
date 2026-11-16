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

// 流式问答（SSE，2026-09-20，契约 docs/stream-contract.md）：
// POST + fetch ReadableStream 逐条解析 `data:` 帧，onEvent 收到 {status/token/done/error}
export async function chatStream(body, onEvent) {
  const res = await fetch('/api/employee/chat/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body)
  })
  if (!res.ok || !res.body) throw new Error('HTTP ' + res.status)
  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buf = ''
  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buf += decoder.decode(value, { stream: true })
    const parts = buf.split('\n\n')
    buf = parts.pop()
    for (const part of parts) {
      const line = part.split('\n').find((l) => l.startsWith('data: '))
      if (!line) continue
      let evt
      try { evt = JSON.parse(line.slice(6)) } catch (e) { continue }
      onEvent(evt)
    }
  }
}
