import axios from 'axios'
import { ElMessage } from 'element-plus'

// 商城 API 封装（对接后端 src/api/routes/shop.py，数据源：B 的 data/raw + C 侧订单/地址/资料表）
// 统一返回格式 {code, message, data, trace_id}，code=0 表示成功（SDD 5.2）
const http = axios.create({
  baseURL: '/api',
  timeout: 30000 // 客户端超时建议30秒（SDD 5.4）
})

// 请求拦截：自动携带消费者端 token（key 与 auth.js 保持一致，避免与员工端互串）
const TOKEN_KEY = 'zhida_consumer_token'
http.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY)
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// 响应拦截：code=0 直接返回 body；1002 未登录提示跳登录；其余统一提示
http.interceptors.response.use(
  (res) => {
    const body = res.data
    if (body.code === 0) return body
    if (body.code === 1002) {
      ElMessage.warning('请先登录')
      setTimeout(() => {
        if (!location.pathname.includes('/login')) location.href = '/login'
      }, 600)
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

// ============ 游客公开接口 ============

/** 首页聚合：分类 / 热门标签 / 热卖商品 / 公告 */
export async function fetchHome() {
  const res = await http.get('/shop/home')
  return res.data
}

/** 商品搜索：keyword / category / page / page_size */
export async function searchGoods(params = {}) {
  const res = await http.get('/shop/goods/search', { params })
  return res.data
}

/** 优惠券列表（生效中） */
export async function fetchCoupons() {
  const res = await http.get('/shop/coupon/list')
  return res.data
}

/** 领取优惠券（2026-09-18 修复：领取落库，下单可抵扣） */
export async function claimCoupon(couponId) {
  const res = await http.post('/shop/coupon/claim', { coupon_id: couponId })
  return res.data
}

/** 我的已领优惠券（生效中） */
export async function fetchMyCoupons() {
  const res = await http.get('/shop/coupon/mine')
  return res.data
}

// ============ 个人资料（个人设置页） ============

/** 查询个人资料（未设置过时返回默认模板） */
export async function fetchProfile() {
  const res = await http.get('/shop/user/profile')
  return res.data
}

/** 保存个人资料 {nickname, avatar_color, gender, birthday, bio} */
export async function updateProfile(payload) {
  const res = await http.put('/shop/user/profile', payload)
  return res.data
}

// ============ 收货地址 ============

/** 地址列表（默认地址排前） */
export async function fetchAddresses() {
  const res = await http.get('/shop/address/list')
  return res.data
}

/** 新增地址 */
export async function createAddress(payload) {
  const res = await http.post('/shop/address', payload)
  return res.data
}

/** 修改地址 */
export async function updateAddress(addressId, payload) {
  const res = await http.put(`/shop/address/${addressId}`, payload)
  return res.data
}

/** 删除地址 */
export async function deleteAddress(addressId) {
  const res = await http.delete(`/shop/address/${addressId}`)
  return res.data
}

/** 设为默认地址 */
export async function setDefaultAddress(addressId) {
  const res = await http.put(`/shop/address/${addressId}/default`, {})
  return res.data
}

// ============ 订单 + 模拟支付 ============

/** 订单列表（分页，按下单时间倒序） */
export async function fetchOrders(params = {}) {
  const res = await http.get('/shop/order/list', { params })
  return res.data
}

/** 订单详情（含商品明细） */
export async function fetchOrderDetail(orderId) {
  const res = await http.get(`/shop/order/${orderId}`)
  return res.data
}

/** 创建订单 {address_id, coupon_id?, remark, items:[{goods_id, qty}]} */
export async function createOrder(payload) {
  const res = await http.post('/shop/order/create', payload)
  return res.data
}

/** 模拟支付（pending → paid） */
export async function payOrder(orderId) {
  const res = await http.post(`/shop/order/pay/${orderId}`, {})
  return res.data
}

/** 取消订单（pending → cancelled） */
export async function cancelOrder(orderId) {
  const res = await http.post(`/shop/order/cancel/${orderId}`, {})
  return res.data
}
