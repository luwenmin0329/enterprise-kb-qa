<template>
  <div class="admin-layout">
    <aside class="sidebar">
      <div class="brand">
        <span class="brand-icon"></span>
        <div class="brand-text">
          <div class="brand-name">网上购物商城</div>
          <div class="brand-sub">管理后台</div>
        </div>
      </div>
      <nav class="nav">
        <router-link to="/admin/dashboard" class="nav-item" active-class="active">
          <el-icon><DataAnalysis /></el-icon> 统计面板
        </router-link>
        <router-link to="/admin/knowledge" class="nav-item" active-class="active">
          <el-icon><Collection /></el-icon> 知识库管理
        </router-link>
        <router-link to="/admin/permission" class="nav-item" active-class="active">
          <el-icon><Lock /></el-icon> 权限配置
        </router-link>
        <router-link to="/admin/logs" class="nav-item" active-class="active">
          <el-icon><Document /></el-icon> 日志查看
        </router-link>
        <router-link to="/admin/products" class="nav-item" active-class="active">
          <el-icon><Goods /></el-icon> 管理商品
        </router-link>
        <router-link to="/admin/coupons" class="nav-item" active-class="active">
          <el-icon><Ticket /></el-icon> 管理优惠券
        </router-link>
        <router-link to="/admin/orders" class="nav-item" active-class="active">
          <el-icon><List /></el-icon> 管理订单
        </router-link>
        <router-link to="/admin/users" class="nav-item" active-class="active">
          <el-icon><User /></el-icon> 管理账号
        </router-link>
      </nav>
      <div class="side-footer">
        <router-link to="/employee/chat" class="nav-item">
          <el-icon><ChatDotRound /></el-icon> 返回对话
        </router-link>
        <a class="nav-item" @click="doLogout"><el-icon><SwitchButton /></el-icon> 退出登录</a>
      </div>
    </aside>
    <main class="content">
      <slot />
    </main>
  </div>
</template>

<script setup>
// 管理后台布局：侧边栏 + 内容区（SDD 3.1.3 管理员后台；样式与商城首页统一）
import { useRouter } from 'vue-router'
import { ElMessageBox } from 'element-plus'
import { DataAnalysis, Collection, Lock, Document, ChatDotRound, SwitchButton, Goods, Ticket, List, User } from '@element-plus/icons-vue'
import { logout } from '../api/auth'

const router = useRouter()

async function doLogout() {
  try {
    await ElMessageBox.confirm('确认退出登录？', '提示', { type: 'warning' })
  } catch (e) {
    return
  }
  try { await logout() } catch (e) { /* 忽略登出失败 */ }
  localStorage.removeItem('zhida_token')
  localStorage.removeItem('zhida_user_role')
  localStorage.removeItem('zhida_username')
  router.replace('/login')
}
</script>

<style scoped>
.admin-layout { display: flex; height: 100vh; background: #f5f6fa; }
.sidebar {
  width: 210px;
  background: #fff;
  border-right: 1px solid #eef0f5;
  color: #4b5565;
  display: flex;
  flex-direction: column;
  flex-shrink: 0;
}
.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 18px 16px;
  border-bottom: 1px solid #f2f4f8;
}
.brand-icon {
  width: 32px; height: 32px; border-radius: 9px;
  background: linear-gradient(135deg, #1677ff, #4e9bff);
  position: relative; flex-shrink: 0;
}
.brand-icon::after {
  content: '';
  position: absolute; left: 9px; top: 9px;
  width: 14px; height: 14px; border-radius: 50%;
  border: 2.5px solid #fff;
}
.brand-text { line-height: 1.25; }
.brand-name { font-size: 15px; font-weight: 700; color: #1f2d3d; }
.brand-sub { font-size: 12px; color: #9aa3b5; }
.nav { flex: 1; padding: 10px 0; }
.nav-item {
  position: relative;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 16px;
  color: #4b5565;
  cursor: pointer;
  font-size: 14px;
  border-left: 3px solid transparent;
}
.nav-item:hover { background: #f0f6ff; color: #1677ff; }
.nav-item.active { background: #eaf2ff; color: #1677ff; font-weight: 600; border-left-color: #1677ff; }
.side-footer { border-top: 1px solid #f2f4f8; padding: 10px 0; }
.content { flex: 1; overflow-y: auto; background: #f5f6fa; padding: 20px; }
</style>
