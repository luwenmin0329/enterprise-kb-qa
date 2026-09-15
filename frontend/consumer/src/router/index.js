import { createRouter, createWebHistory } from 'vue-router'
import Mall from '../views/Mall.vue'
import Search from '../views/Search.vue'
import Cart from '../views/Cart.vue'
import Coupon from '../views/Coupon.vue'
import Message from '../views/Message.vue'
import Login from '../views/Login.vue'

// 消费者端路由（SDD 3.1.4 路由表）
// / 与 /consumer/chat 渲染商城首页（含 AI 客服对话窗）；搜索/购物车/优惠券/消息为独立子页
// /login 为登录/注册页（登录注册双 Tab 单页，游客可浏览商城，登录不强制）
const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'mall', component: Mall },
    { path: '/consumer/chat', name: 'consumer-chat', component: Mall },
    { path: '/search', name: 'search', component: Search },
    { path: '/cart', name: 'cart', component: Cart },
    { path: '/coupon', name: 'coupon', component: Coupon },
    { path: '/message', name: 'message', component: Message },
    { path: '/login', name: 'login', component: Login }
  ]
})

export default router
