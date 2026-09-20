<template>
  <AdminNav>
    <h2 class="page-title">管理账号</h2>
    <p class="desc">系统用户增删改查（内存存储，重启后回到初始数据）。</p>
    <div class="toolbar">
      <el-button type="primary" size="small" @click="openAdd">+ 新增用户</el-button>
    </div>
    <el-table :data="list" v-loading="loading" stripe size="small">
      <el-table-column prop="user_id" label="ID" width="60" />
      <el-table-column prop="username" label="用户名" width="140" />
      <el-table-column prop="role_name" label="角色" width="100">
        <template #default="{ row }">
          <el-tag size="small" :type="roleType(row.role_name)">{{ row.role_name }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="endpoint" label="端" width="100" />
      <el-table-column prop="consumer_id" label="消费者ID" width="120" />
      <el-table-column label="操作" width="180">
        <template #default="{ row }">
          <el-button size="small" link type="primary" @click="openEdit(row)">改密码/角色</el-button>
          <el-button size="small" link type="danger" @click="del(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialog" :title="editing ? '编辑用户' : '新增用户'" width="480px">
      <el-form :model="form" label-width="80px" size="small">
        <el-form-item label="用户名" v-if="!editing">
          <el-input v-model="form.username" />
        </el-form-item>
        <el-form-item :label="editing ? '新密码' : '密码'">
          <el-input v-model="form.password" type="password" placeholder="留空则不修改" />
        </el-form-item>
        <el-form-item label="角色">
          <el-select v-model="form.role_id">
            <el-option v-for="r in roles" :key="r.role_id" :label="r.role_name" :value="r.role_id" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button size="small" @click="dialog = false">取消</el-button>
        <el-button size="small" type="primary" :loading="saving" @click="submit">保存</el-button>
      </template>
    </el-dialog>
  </AdminNav>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import http from '../../api/request'
import AdminNav from '../../components/AdminNav.vue'

const list = ref([])
const loading = ref(false)
const dialog = ref(false)
const saving = ref(false)
const editing = ref(null)
const roles = ref([
  { role_id: 1, role_name: '消费者' },
  { role_id: 2, role_name: '客服' },
  { role_id: 3, role_name: '运营' },
  { role_id: 4, role_name: '新人' },
  { role_id: 5, role_name: '管理员' },
])
const form = ref({ username: '', password: '', role_id: 2 })

function roleType(r) {
  return { '管理员': 'danger', '客服': 'primary', '运营': 'success', '新人': 'warning', '消费者': 'info' }[r] || 'info'
}

async function load() {
  loading.value = true
  try {
    const r = await http.get('/admin/user/list')
    list.value = r.data.items || []
  } catch (e) { ElMessage.error('加载失败') } finally { loading.value = false }
}
function openAdd() {
  editing.value = null
  form.value = { username: '', password: '', role_id: 2 }
  dialog.value = true
}
function openEdit(row) {
  editing.value = row
  form.value = { username: row.username, password: '', role_id: row.role_id }
  dialog.value = true
}
async function submit() {
  saving.value = true
  try {
    if (editing.value) {
      await http.put(`/admin/user/update/${editing.value.user_id}`, {
        password: form.value.password, role_id: form.value.role_id
      })
      ElMessage.success('已更新')
    } else {
      await http.post('/admin/user/add', form.value)
      ElMessage.success('已新增')
    }
    dialog.value = false
    load()
  } catch (e) {
    ElMessage.error(e.response?.data?.message || e.message || '失败')
  } finally { saving.value = false }
}
async function del(row) {
  try {
    await ElMessageBox.confirm(`确认删除用户 ${row.username}？`, '提示', { type: 'warning' })
  } catch (e) { return }
  try {
    await http.delete(`/admin/user/delete/${row.user_id}`)
    ElMessage.success('已删除')
    load()
  } catch (e) {
    ElMessage.error(e.response?.data?.message || '删除失败')
  }
}
onMounted(load)
</script>
<style scoped>.page-title{font-size:20px;margin:0 0 6px}.desc{color:#888;font-size:13px;margin:0 0 12px}.toolbar{margin-bottom:12px}</style>
