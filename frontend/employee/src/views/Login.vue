<template>
  <div class="login-page">
    <div class="login-card">
      <div class="brand-row">
        <span class="brand-icon"></span>
        <div class="brand-text">
          <h1 class="brand">网上购物商城</h1>
          <p class="brand-sub">员工端 · 智能客服工作台</p>
        </div>
      </div>
      <p class="slogan">电商企业双端智能问答 Agent 系统</p>
      <el-form ref="formRef" :model="form" :rules="rules" size="large" @submit.prevent="onLogin">
        <el-form-item prop="username">
          <el-input v-model="form.username" placeholder="账号" :prefix-icon="User" clearable />
        </el-form-item>
        <el-form-item prop="password">
          <el-input v-model="form.password" type="password" placeholder="密码" show-password
                    :prefix-icon="Lock" @keyup.enter="onLogin" />
        </el-form-item>
        <el-button type="primary" class="submit" :loading="loading" @click="onLogin">
          登 录
        </el-button>
      </el-form>

      <el-divider>演示账号（密码统一 123456）</el-divider>
      <div class="quick-accounts">
        <el-tag v-for="acc in accounts" :key="acc.username" class="acc"
                :type="acc.role === '管理员' ? 'danger' : (acc.role === '客服' ? 'primary' : 'info')"
                @click="fill(acc)">{{ acc.role }}：{{ acc.username }}</el-tag>
      </div>

      <div class="foot">
        <span class="tip">员工账号由管理员分配，可联系管理员开通</span>
        <a class="back-home" href="http://localhost:5173" target="_blank" rel="noopener">去消费者商城 →</a>
      </div>
    </div>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { User, Lock } from '@element-plus/icons-vue'
import { login } from '../api/auth'

const router = useRouter()
const route = useRoute()

const form = reactive({ username: 'kefu_001', password: '123456' })
const loading = ref(false)

// 表单校验：账号/密码必填（与消费者端登录页规则一致）
const formRef = ref()
const rules = {
  username: [{ required: true, message: '请输入账号', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }]
}

const accounts = [
  { role: '客服', username: 'kefu_001' },
  { role: '运营', username: 'yunying_001' },
  { role: '新人', username: 'xinren_001' },
  { role: '管理员', username: 'admin_001' }
]

function fill(acc) {
  form.username = acc.username
  form.password = '123456'
}

async function onLogin() {
  // Element Plus 2.x：validate() 无回调时通过返回 Promise<true>、失败直接 reject
  // 不能用旧版写法 (await validate()).valid —— 那会恒为 undefined 导致"校验通过也 return、请求永不发出"
  try {
    await formRef.value.validate()
  } catch {
    return // 校验未通过（组件内已展示错误提示）
  }
  loading.value = true
  try {
    const res = await login(form.username, form.password)
    const { token, user_role: role, username } = res.data
    // token 与角色存入 localStorage（SDD 3.1.4）
    localStorage.setItem('zhida_token', token)
    localStorage.setItem('zhida_user_role', role)
    localStorage.setItem('zhida_username', username)
    ElMessage.success(`欢迎，${username}（${role}）`)
    const redirect = route.query.redirect
    if (redirect) router.replace(redirect)
    else if (role === '管理员') router.replace('/admin/dashboard')
    else router.replace('/employee/chat')
  } catch (e) {
    // 错误提示已由 request 拦截器统一处理
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-page {
  height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #1677ff 0%, #4e9bff 55%, #7ab8ff 100%);
  position: relative;
  overflow: hidden;
}
.login-page::before,
.login-page::after {
  content: '';
  position: absolute;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.10);
}
.login-page::before { width: 360px; height: 360px; top: -120px; left: -100px; }
.login-page::after { width: 280px; height: 280px; bottom: -100px; right: -80px; }
.login-card {
  position: relative;
  width: 400px;
  padding: 36px 36px 26px;
  background: #fff;
  border-radius: 16px;
  box-shadow: 0 16px 48px rgba(18, 86, 186, 0.28);
}
.brand-row { display: flex; align-items: center; gap: 12px; justify-content: center; margin-bottom: 6px; }
.brand-icon {
  width: 40px; height: 40px; border-radius: 12px;
  background: linear-gradient(135deg, #1677ff, #4e9bff);
  position: relative; flex-shrink: 0;
}
.brand-icon::after {
  content: '';
  position: absolute; left: 11px; top: 11px;
  width: 18px; height: 18px; border-radius: 50%;
  border: 3px solid #fff;
}
.brand-text { text-align: left; }
.brand { font-size: 24px; color: #1f2d3d; line-height: 1.2; }
.brand-sub { font-size: 12px; color: #7a8699; margin-top: 2px; }
.slogan {
  text-align: center;
  color: #8a93a6;
  font-size: 13px;
  margin-bottom: 24px;
  margin-top: 4px;
}
.submit { width: 100%; }
.quick-accounts { display: flex; flex-wrap: wrap; gap: 8px; justify-content: center; }
.acc { cursor: pointer; }
.foot { margin-top: 16px; text-align: center; }
.tip { display: block; font-size: 12px; color: #b0b8c6; margin-bottom: 6px; }
.back-home { font-size: 13px; color: #1677ff; }
.back-home:hover { text-decoration: underline; }
</style>
