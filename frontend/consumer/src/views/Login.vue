<template>
  <div class="auth-page">
    <div class="auth-card">
      <!-- 品牌区 -->
      <div class="brand-row">
        <span class="brand-icon"></span>
        <div class="brand-text">
          <h1 class="brand">网上购物商城</h1>
          <p class="brand-sub">消费者端 · AI 智能客服</p>
        </div>
      </div>
      <p class="slogan">电商企业双端智能问答 Agent 系统</p>

      <!-- 登录 / 注册 切换 -->
      <div class="tabs">
        <span class="tab" :class="{ on: mode === 'login' }" @click="mode = 'login'">登 录</span>
        <span class="tab" :class="{ on: mode === 'register' }" @click="mode = 'register'">注 册</span>
      </div>

      <!-- 登录表单 -->
      <el-form v-if="mode === 'login'" ref="loginFormRef" :model="loginForm" :rules="loginRules"
               size="large" label-position="top" @submit.prevent="onLogin">
        <el-form-item prop="username">
          <el-input v-model="loginForm.username" placeholder="账号" :prefix-icon="User"
                    clearable @keyup.enter="onLogin" />
        </el-form-item>
        <el-form-item prop="password">
          <el-input v-model="loginForm.password" type="password" placeholder="密码" show-password
                    :prefix-icon="Lock" @keyup.enter="onLogin" />
        </el-form-item>
        <el-button type="primary" class="submit" :loading="loading" @click="onLogin">登 录</el-button>
      </el-form>

      <!-- 注册表单（设置密码：最少 6 位 + 确认密码） -->
      <el-form v-else ref="regFormRef" :model="regForm" :rules="regRules"
               size="large" label-position="top" @submit.prevent="onRegister">
        <el-form-item prop="username">
          <el-input v-model="regForm.username" placeholder="设置账号（唯一）" :prefix-icon="User"
                    clearable @keyup.enter="onRegister" />
        </el-form-item>
        <el-form-item prop="password">
          <el-input v-model="regForm.password" type="password" placeholder="设置密码（最少 6 位）" show-password
                    :prefix-icon="Lock" @keyup.enter="onRegister" />
        </el-form-item>
        <el-form-item prop="confirm">
          <el-input v-model="regForm.confirm" type="password" placeholder="确认密码" show-password
                    :prefix-icon="Lock" @keyup.enter="onRegister" />
        </el-form-item>
        <el-button type="primary" class="submit" :loading="loading" @click="onRegister">注 册</el-button>
      </el-form>

      <!-- 演示账号（登录 Tab 展示） -->
      <template v-if="mode === 'login'">
        <el-divider>演示账号</el-divider>
        <div class="quick-accounts">
          <el-tag type="primary" class="acc" @click="fillDemo">消费者：consumer_001</el-tag>
          <el-tag class="acc" @click="fillDemo">密码：123456</el-tag>
        </div>
      </template>

      <!-- 返回商城 -->
      <div class="foot">
        <router-link to="/" class="back-home">← 返回商城首页</router-link>
      </div>
    </div>
  </div>
</template>

<script setup>
// 消费者端登录/注册页：登录与注册双 Tab 单页（SDD 3.1.4 路由表新增 /login）
// - 登录：对接 POST /api/auth/login（演示账号 consumer_001 / 123456）
// - 注册：对接 POST /api/auth/register（设置密码 ≥6 位，注册即登录并跳首页）
// - Demo 说明：注册账号存后端内存，重启后端后需重新注册
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { User, Lock } from '@element-plus/icons-vue'
import { login, register } from '../api/auth'

const router = useRouter()
const route = useRoute()

const mode = ref('login') // login | register
const loading = ref(false)

// ---------- 登录表单 ----------
const loginFormRef = ref()
const loginForm = reactive({ username: '', password: '' })
const loginRules = {
  username: [{ required: true, message: '请输入账号', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }]
}

// ---------- 注册表单（密码一致性校验） ----------
const regFormRef = ref()
const regForm = reactive({ username: '', password: '', confirm: '' })
const regRules = {
  username: [{ required: true, message: '请输入账号', trigger: 'blur' }],
  password: [
    { required: true, message: '请设置密码', trigger: 'blur' },
    { min: 6, max: 128, message: '密码长度 6~128 位', trigger: 'blur' }
  ],
  confirm: [
    { required: true, message: '请再次输入密码', trigger: 'blur' },
    {
      validator: (_r, v, cb) => {
        if (v !== regForm.password) cb(new Error('两次输入的密码不一致'))
        else cb()
      },
      trigger: 'blur'
    }
  ]
}

/** 一键填充演示账号 */
function fillDemo() {
  loginForm.username = 'consumer_001'
  loginForm.password = '123456'
}

/** 登录：成功后跳首页（或 redirect 指定页） */
async function onLogin() {
  // Element Plus 2.x：validate() 无回调时通过返回 Promise<true>、失败直接 reject
  // 不能用旧版写法 (await validate()).valid —— 那会恒为 undefined 导致"校验通过也 return、请求永不发出"
  try {
    await loginFormRef.value.validate()
  } catch {
    return // 校验未通过（组件内已展示错误提示）
  }
  loading.value = true
  try {
    const data = await login(loginForm.username.trim(), loginForm.password)
    ElMessage.success(`欢迎回来，${data.username}`)
    const redirect = route.query.redirect
    router.replace(typeof redirect === 'string' && redirect ? redirect : '/')
  } catch (e) {
    // 错误提示已由接口抛出的 message 展示
  } finally {
    loading.value = false
  }
}

/** 注册：成功后自动登录并跳首页 */
async function onRegister() {
  try {
    await regFormRef.value.validate()
  } catch {
    return // 校验未通过（组件内已展示错误提示）
  }
  loading.value = true
  try {
    const data = await register(regForm.username.trim(), regForm.password)
    ElMessage.success(`注册成功，欢迎 ${data.username}！`)
    router.replace('/')
  } catch (e) {
    // 错误提示由后端 message 展示（如账号已存在）
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.auth-page {
  height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #1677ff 0%, #4e9bff 55%, #7ab8ff 100%);
  position: relative;
  overflow: hidden;
}
/* 背景装饰圆 */
.auth-page::before,
.auth-page::after {
  content: '';
  position: absolute;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.10);
}
.auth-page::before { width: 360px; height: 360px; top: -120px; left: -100px; }
.auth-page::after { width: 280px; height: 280px; bottom: -100px; right: -80px; }
.auth-card {
  position: relative;
  width: 400px;
  padding: 36px 36px 24px;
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
  margin-bottom: 18px;
  margin-top: 4px;
}
/* 登录 / 注册 Tab */
.tabs {
  display: flex;
  margin-bottom: 20px;
  border-bottom: 2px solid #f0f2f7;
}
.tab {
  flex: 1;
  text-align: center;
  padding: 10px 0;
  font-size: 15px;
  color: #7a8699;
  cursor: pointer;
  border-bottom: 2px solid transparent;
  margin-bottom: -2px;
}
.tab:hover { color: #1677ff; }
.tab.on { color: #1677ff; font-weight: 700; border-bottom-color: #1677ff; }
.submit { width: 100%; }
.quick-accounts { display: flex; flex-wrap: wrap; gap: 8px; justify-content: center; }
.acc { cursor: pointer; }
.foot { margin-top: 18px; text-align: center; }
.back-home { font-size: 13px; color: #8a93a6; }
.back-home:hover { color: #1677ff; }
</style>
