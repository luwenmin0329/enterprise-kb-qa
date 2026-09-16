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

// 新增：轮询人工客服回复，ChatWindow.vue需要导入 fetchHumanReplies
export async function fetchHumanReplies({ consumerId, sessionId }) {
  const res = await http.get('/consumer/human-replies', {
    params: { consumer_id: consumerId, session_id: sessionId }
  })
  return res.data
}
