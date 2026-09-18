import { computed, reactive } from 'vue'

// ============ 商城演示数据（非真实在售商品） ============

// 商品列表：id / 名称 / 价格(元) / 分类 / 标签 / 缩略图底色
export const products = [
  { id: 'wm01', name: '海尔滚筒洗衣机10KG 洗烘一体', price: 2799, category: '家用电器', tag: '热销', bg: 'linear-gradient(135deg,#e8f2ff,#cfe3ff)' },
  { id: 'midea01', name: '美的变频空调 1.5匹 新一级能效', price: 2399, category: '家用电器', tag: '促销', bg: 'linear-gradient(135deg,#e6f7f0,#c6ecdd)' },
  { id: 'sam01', name: '三星Galaxy S24 Ultra 512GB 星河黑', price: 9699, category: '手机数码', tag: '高端', bg: 'linear-gradient(135deg,#f0f0f4,#d9dbe3)' },
  { id: 'xm01', name: '小米平板6S Pro 12.4英寸', price: 3299, category: '手机数码', tag: '新品', bg: 'linear-gradient(135deg,#fff3e2,#ffe0bd)' },
  { id: 'iphone01', name: 'iPhone 15 Pro Max 256GB 原色钛金属', price: 9999, category: '手机数码', tag: '高端', bg: 'linear-gradient(135deg,#f2f4f8,#dce1e8)' },
  { id: 'dell01', name: '戴尔灵越16 轻薄本 i7-13620H', price: 5499, category: '电脑办公', tag: '性价比', bg: 'linear-gradient(135deg,#eef1f6,#d8dfea)' },
  { id: 'logi01', name: '罗技MX Master 3S 无线鼠标', price: 699, category: '电脑办公', tag: '智能', bg: 'linear-gradient(135deg,#f3ede8,#e4d8cc)' },
  { id: 'sk01', name: '珀莱雅红宝石精华 50ml', price: 329, category: '美妆个护', tag: '新品', bg: 'linear-gradient(135deg,#fdeef0,#f8d3da)' },
  { id: 'nike01', name: 'Nike Air Force 1 运动鞋', price: 799, category: '运动户外', tag: '时尚', bg: 'linear-gradient(135deg,#f0f4f0,#d9e6d9)' },
  { id: 'nike02', name: 'Nike 双肩包 大容量', price: 269, category: '服装鞋包', tag: '实用', bg: 'linear-gradient(135deg,#f6f2ea,#e8ddc9)' },
  { id: 'food01', name: '三只松鼠坚果礼盒 1899g', price: 128, category: '食品生鲜', tag: '促销', bg: 'linear-gradient(135deg,#fff7e8,#ffe6bd)' },
  { id: 'bed01', name: '水星家纺四件套 全棉', price: 399, category: '家居家装', tag: '品牌精选', bg: 'linear-gradient(135deg,#f0ecff,#ded2ff)' }
]

export const productsById = Object.fromEntries(products.map((p) => [p.id, p]))

// 主题市场分类（参照设计稿）
export const categories = [
  '手机数码', '电脑办公', '家用电器', '服装鞋包',
  '美妆个护', '家居家装', '食品生鲜', '运动户外'
]

// 热门标签（参照设计稿）
export const hotTags = [
  '热销', '新品', '促销', '限时特惠', '品牌精选', '高端',
  '性价比', '时尚', '实用', '智能', '环保', '健康'
]

// 优惠券（演示）
export const coupons = [
  { id: 'cp01', amount: 20, condition: '满99可用', scope: '新人专享', color: '#ff8a3d' },
  { id: 'cp02', amount: 30, condition: '满199可用', scope: '全场通用', color: '#1677ff' },
  { id: 'cp03', amount: 80, condition: '满499可用', scope: '家电专场', color: '#1c9d55' },
  { id: 'cp04', amount: 150, condition: '满999可用', scope: '手机数码专享', color: '#7a5cff' }
]

// 消息通知（演示）
export const notices = [
  { id: 'n01', type: '公告', title: '近期物流高峰期，请您耐心等待', time: '2026-09-15 10:20' },
  { id: 'n02', type: '活动', title: '限时特惠专区上线，家电低至 5 折', time: '2026-09-14 18:30' },
  { id: 'n03', type: '客服', title: '您的售后工单已处理完成，请查收', time: '2026-09-13 15:40' },
  { id: 'n04', type: '系统', title: 'AI 智能客服已接入售后知识库，支持 7×24 小时咨询', time: '2026-09-12 09:00' }
]

// ============ 购物车状态（Demo：localStorage 持久化，刷新/跨页保留） ============
// 联调说明：商品可能来自后端 /api/shop（B 数据 id 如 P0001，不在本地 products 内），
// 因此购物车条目保存「商品快照」（name/price/category/bg/image_url），购物车页优先读快照展示。
// 2026-09-18 修复：默认购物车不再预置演示商品（此前预置的海尔/三星属本地演示商品，结算页会拒绝，
// 造成「购物车里放着不能买的商品」的困惑）；清空操作会持久化到 localStorage（不再刷新后恢复）。
const CART_KEY = 'zhida_cart'
const DEFAULT_CART = []

function loadCart() {
  try {
    const raw = localStorage.getItem(CART_KEY)
    if (raw) {
      const list = JSON.parse(raw)
      // 2026-09-18 修复：接受空数组（用户清空后保持空），不再因空数组回退默认
      if (Array.isArray(list)) return list
    }
  } catch (e) { /* 忽略损坏数据 */ }
  return DEFAULT_CART.map((i) => ({ ...i }))
}

function saveCart() {
  try {
    // 持久化商品快照，保证刷新后购物车仍能正确展示（含后端商品）
    localStorage.setItem(CART_KEY, JSON.stringify(cartItems.map((i) => ({
      id: i.id, qty: i.qty, name: i.name, price: i.price, category: i.category, bg: i.bg, image_url: i.image_url
    }))))
  } catch (e) { /* 忽略 */ }
}

export const cartItems = reactive(loadCart())

export const cartCount = computed(() => cartItems.reduce((s, i) => s + i.qty, 0))
export const cartTotal = computed(() =>
  cartItems.reduce((s, i) => s + ((i.price != null ? i.price : (productsById[i.id]?.price || 0)) * i.qty), 0)
)

/** 加购：传入商品对象（含快照字段）或商品 id（仅本地商品） */
export function addToCart(item) {
  const id = typeof item === 'string' ? item : item.id
  const exist = cartItems.find((i) => i.id === id)
  if (exist) {
    exist.qty += 1
    // 快照以最新商品信息为准（2026-09-18 补 image_url：后端商品购物车显示真实主图）
    if (typeof item === 'object') {
      if (item.name) exist.name = item.name
      if (item.price != null) exist.price = item.price
      if (item.category) exist.category = item.category
      if (item.bg) exist.bg = item.bg
      if (item.image_url) exist.image_url = item.image_url
    }
  } else if (typeof item === 'object') {
    cartItems.push({ id: item.id, qty: 1, name: item.name, price: item.price, category: item.category, bg: item.bg, image_url: item.image_url })
  } else {
    cartItems.push({ id: item, qty: 1 })
  }
  saveCart()
}

/** 清空购物车（2026-09-18 修复：写入 localStorage，刷新后保持空） */
export function clearCart() {
  cartItems.splice(0, cartItems.length)
  saveCart()
}

export function setQty(id, qty) {
  const item = cartItems.find((i) => i.id === id)
  if (!item) return
  if (qty <= 0) {
    const idx = cartItems.findIndex((i) => i.id === id)
    cartItems.splice(idx, 1)
  } else {
    item.qty = qty
  }
  saveCart()
}
