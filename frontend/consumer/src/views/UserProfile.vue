<template>
  <div class="profile-page">
    <SubPageHeader title="个人设置" />

    <!-- 头像 + 昵称 -->
    <div class="card avatar-card">
      <div class="avatar" :style="{ background: form.avatar_color }">
        {{ avatarChar }}
      </div>
      <div class="avatar-info">
        <div class="username">{{ username }}</div>
        <div class="tip">头像底色可自选，昵称用于购物车/订单展示</div>
      </div>
    </div>

    <!-- 资料表单 -->
    <div class="card form-card">
      <div class="field">
        <label>昵称</label>
        <el-input v-model="form.nickname" placeholder="给自己起个昵称（留空则显示账号）" maxlength="20" clearable />
      </div>

      <div class="field">
        <label>头像颜色</label>
        <div class="colors">
          <span v-for="c in AVATAR_COLORS" :key="c" class="color-dot"
                :style="{ background: c }" :class="{ on: form.avatar_color === c }"
                @click="form.avatar_color = c"></span>
        </div>
      </div>

      <div class="field">
        <label>性别</label>
        <el-radio-group v-model="form.gender">
          <el-radio value="男">男</el-radio>
          <el-radio value="女">女</el-radio>
          <el-radio value="保密">保密</el-radio>
        </el-radio-group>
      </div>

      <div class="field">
        <label>生日</label>
        <el-date-picker v-model="form.birthday" type="date" value-format="YYYY-MM-DD"
                        placeholder="选择生日（可选）" style="width: 100%" />
      </div>

      <div class="field">
        <label>个人简介</label>
        <el-input v-model="form.bio" type="textarea" :rows="3" maxlength="200" show-word-limit
                  placeholder="介绍一下自己吧（可选）" />
      </div>

      <el-button type="primary" class="save-btn" :loading="saving" @click="save">保 存</el-button>
    </div>
  </div>
</template>

<script setup>
// 个人设置页（C 侧 Demo，2026-09-15）：昵称 / 头像颜色 / 性别 / 生日 / 简介
// 对接 GET/PUT /api/shop/user/profile；未登录时接口返回 1002 自动跳登录页
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import SubPageHeader from '../components/SubPageHeader.vue'
import { fetchProfile, updateProfile } from '../api/shop'
import { getLoginUsername } from '../api/auth'

const AVATAR_COLORS = ['#1677ff', '#4e9bff', '#1c9d55', '#7a5cff', '#ff8a3d', '#e5484d', '#13c2c2', '#2f54eb']

const username = ref(getLoginUsername() || '')
const saving = ref(false)
const form = reactive({ nickname: '', avatar_color: '#1677ff', gender: '保密', birthday: '', bio: '' })

const avatarChar = computed(() => {
  const name = form.nickname || username.value
  return name ? name.slice(0, 1).toUpperCase() : '客'
})

onMounted(async () => {
  try {
    const p = await fetchProfile()
    Object.assign(form, {
      nickname: p.nickname || '',
      avatar_color: p.avatar_color || '#1677ff',
      gender: p.gender || '保密',
      birthday: p.birthday || '',
      bio: p.bio || ''
    })
    if (!username.value) username.value = p.username || ''
  } catch (e) {
    // 未登录等场景：拦截器已提示并跳登录
  }
})

async function save() {
  saving.value = true
  try {
    await updateProfile({
      nickname: form.nickname.trim(),
      avatar_color: form.avatar_color,
      gender: form.gender,
      birthday: form.birthday || '',
      bio: form.bio.trim()
    })
    ElMessage.success('个人资料已保存')
  } catch (e) {
    // 错误已由拦截器提示
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.profile-page { min-height: 100vh; background: #f5f6fa; padding-bottom: 40px; }
.card {
  max-width: 560px;
  margin: 16px auto 0;
  background: #fff;
  border-radius: 12px;
  border: 1px solid #eef0f5;
  padding: 20px;
}
.avatar-card { display: flex; align-items: center; gap: 16px; }
.avatar {
  width: 64px;
  height: 64px;
  border-radius: 50%;
  color: #fff;
  font-size: 26px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.avatar-info .username { font-size: 16px; font-weight: 700; color: #1f2d3d; }
.avatar-info .tip { font-size: 12px; color: #9aa3b5; margin-top: 4px; }
.form-card { padding-bottom: 28px; }
.field { margin-bottom: 18px; }
.field label {
  display: block;
  font-size: 13px;
  color: #4b5565;
  margin-bottom: 8px;
  font-weight: 600;
}
.colors { display: flex; gap: 10px; flex-wrap: wrap; }
.color-dot {
  width: 30px;
  height: 30px;
  border-radius: 50%;
  cursor: pointer;
  border: 3px solid transparent;
  box-shadow: 0 0 0 1px rgba(31, 45, 61, 0.08);
}
.color-dot.on { border-color: #1f2d3d; }
.save-btn { width: 100%; height: 40px; margin-top: 6px; }
</style>
