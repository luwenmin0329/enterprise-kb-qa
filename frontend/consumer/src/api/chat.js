import axios from 'axios'

// 消费者端 API 封装（SDD 5.2.2）
// 说明：统一返回格式 {code, message, data, trace_id}，code=0 表示成功（SDD 5.2）
const http = axios.create({
  baseURL: '/api',
  timeout: 30000 // 客户端超时建议30秒（SDD 5.4）
})

export async function sendChat({ query, sessionId, consumerId }) {
  const res = await http.post('/consumer/chat', {
    query,
    session_id: sessionId,
    consumer_id: consumerId
  })
  return res.data
}

export async function fetchHistory({ consumerId, sessionId }) {
  const res = await http.get('/consumer/history', {
    params: { consumer_id: consumerId, session_id: sessionId }
  })
  return res.data
}

export async function fetchHumanReplies({ sessionId, consumerId }) {
  const res = await http.get('/consumer/human-replies', {
    params: { session_id: sessionId, consumer_id: consumerId }
  })
  return res.data
}

// 消费者主动结束人工会话（2026-09-18：与员工端"结束对话"对称）
// 人工模式下消费者发消息到人工会话（不调 AI，客服回复靠轮询）
export async function sendHumanMessage({ sessionId, consumerId, query }) {
  return http.post('/consumer/human-send', {
    session_id: sessionId,
    consumer_id: consumerId,
    query
  })
}

export async function endHumanSession({ sessionId, consumerId }) {
  const res = await http.post('/consumer/human-end', {
    session_id: sessionId,
    consumer_id: consumerId
  })
  return res.data
}

// 流式问答（SSE，2026-09-20，契约 docs/stream-contract.md）：
// POST + fetch ReadableStream 逐条解析 `data:` 帧，onEvent 收到 {status/token/done/error}
export async function chatStream(body, onEvent) {
  const payload = {
    query: body.query,
    session_id: body.sessionId,
    consumer_id: body.consumerId
  }
  const res = await fetch('/api/consumer/chat/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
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
