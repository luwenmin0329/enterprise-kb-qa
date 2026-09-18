import http from './request'

// 鉴权 API 封装（SDD 5.2.1）
export function login(username, password) {
  return http.post('/auth/login', { username, password })
}

export function logout() {
  return http.post('/auth/logout', {})
}

export function verify() {
  return http.get('/auth/verify')
}
