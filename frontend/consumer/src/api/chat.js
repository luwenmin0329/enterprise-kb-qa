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
export async function endHumanSession({ sessionId, consumerId }) {
  const res = await http.post('/consumer/human-end', {
    session_id: sessionId,
    consumer_id: consumerId
  })
  return res.data
}

// 流式问答（SSE，2026-09-20，契约 docs/stream-contract.md）：
// 用 XMLHttpRequest + onprogress 逐块读取，比 fetch ReadableStream 更可靠地实时收到 token
export function chatStream(body, onEvent) {
  // EventSource 是浏览器原生 SSE API，逐帧实时推送，不会缓冲
  const params = new URLSearchParams({
    query: body.query,
    session_id: body.sessionId || '',
    consumer_id: body.consumerId || ''
  })
  const es = new EventSource('/api/consumer/chat/stream?' + params.toString())
  return new Promise((resolve, reject) => {
    es.onmessage = (e) => {
      let evt
      try { evt = JSON.parse(e.data) } catch (err) { return }
      onEvent(evt)
      if (evt.type === 'done' || evt.type === 'error') {
        es.close()
        resolve()
      }
    }
    es.onerror = () => {
      es.close()
      resolve()  // SSE 正常结束也会触发 error，静默 resolve
    }
  })
}
