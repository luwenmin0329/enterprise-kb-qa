import axios from 'axios'

// 商城 API 封装（对接后端 src/api/routes/shop.py，数据源：B 的 data/raw）
// 统一返回格式 {code, message, data, trace_id}，code=0 表示成功（SDD 5.2）
const http = axios.create({
  baseURL: '/api',
  timeout: 30000 // 客户端超时建议30秒（SDD 5.4）
})

/** 首页聚合：分类 / 热门标签 / 热卖商品 / 公告 */
export async function fetchHome() {
  const res = await http.get('/shop/home')
  return res.data.data
}

/** 商品搜索：keyword / category / page / page_size */
export async function searchGoods(params = {}) {
  const res = await http.get('/shop/goods/search', { params })
  return res.data.data
}

/** 优惠券列表（生效中） */
export async function fetchCoupons() {
  const res = await http.get('/shop/coupon/list')
  return res.data.data
}
