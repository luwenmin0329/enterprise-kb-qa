import { createRouter, createWebHistory } from 'vue-router'

// 员工端路由（SDD 3.1.4 路由表 + 8.2 页面清单）
const routes = [
  { path: '/', redirect: '/login' },
  { path: '/login', name: 'login', component: () => import('../views/Login.vue'), meta: { public: true } },
  { path: '/employee/chat', name: 'employee-chat', component: () => import('../views/chat/Chat.vue'), meta: { title: '员工对话' } },
  { path: '/admin/dashboard', name: 'dashboard', component: () => import('../views/admin/Dashboard.vue'), meta: { title: '统计面板', admin: true } },
  { path: '/admin/knowledge', name: 'knowledge', component: () => import('../views/admin/Knowledge.vue'), meta: { title: '知识库管理', admin: true } },
  { path: '/admin/permission', name: 'permission', component: () => import('../views/admin/Permission.vue'), meta: { title: '权限配置', admin: true } },
  { path: '/admin/logs', name: 'logs', component: () => import('../views/admin/Logs.vue'), meta: { title: '日志查看', admin: true } },
  { path: '/admin/products', name: 'products', component: () => import('../views/admin/Products.vue'), meta: { title: '管理商品', admin: true } },
  { path: '/admin/coupons', name: 'coupons', component: () => import('../views/admin/Coupons.vue'), meta: { title: '管理优惠券', admin: true } },
  { path: '/admin/orders', name: 'orders', component: () => import('../views/admin/Orders.vue'), meta: { title: '管理订单', admin: true } },
  { path: '/admin/users', name: 'users', component: () => import('../views/admin/Users.vue'), meta: { title: '管理账号', admin: true } }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

// 路由守卫（SDD 3.1.4：拦截未登录访问；管理员页面仅管理员可进）
router.beforeEach((to) => {
  // 已登录访问登录页 → 直接进工作台（避免登录后还能看到登录页）
  const token = localStorage.getItem('zhida_token')
  if (to.path === '/login' && token) {
    return { path: '/employee/chat' }
  }
  if (to.meta.public) return true
  const role = localStorage.getItem('zhida_user_role')
  if (!token) {
    return { path: '/login', query: { redirect: to.fullPath } }
  }
  if (to.meta.admin && role !== '管理员') {
    return { path: '/employee/chat' }
  }
  return true
})

export default router
