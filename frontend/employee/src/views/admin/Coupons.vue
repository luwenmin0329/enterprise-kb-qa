<template>
  <AdminNav>
    <h2 class="page-title">管理优惠券</h2>
    <p class="desc">券增删改查（data/raw/products/coupons.json）。券一次性使用，支付后自动核销。</p>
    <div class="toolbar">
      <el-button type="primary" size="small" @click="openAdd">+ 新增券</el-button>
    </div>
    <el-table :data="list" v-loading="loading" stripe size="small">
      <el-table-column prop="coupon_id" label="券ID" width="120" />
      <el-table-column prop="coupon_name" label="券名称" min-width="180" />
      <el-table-column prop="type" label="类型" width="80" />
      <el-table-column label="门槛" width="90">
        <template #default="{ row }">满{{ row.threshold }}</template>
      </el-table-column>
      <el-table-column label="面额" width="90">
        <template #default="{ row }">{{ row.type === '折扣券' ? row.discount + '折' : '¥' + row.discount }}</template>
      </el-table-column>
      <el-table-column prop="scope" label="范围" width="90" />
      <el-table-column label="状态" width="90">
        <template #default="{ row }">
          <el-tag size="small" :type="row.status === '生效中' ? 'success' : 'info'">{{ row.status }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="130">
        <template #default="{ row }">
          <el-button size="small" link type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button size="small" link type="danger" @click="del(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialog" :title="editing ? '编辑券' : '新增券'" width="520px">
      <el-form :model="form" label-width="90px" size="small">
        <el-form-item label="券ID" v-if="!editing"><el-input v-model="form.coupon_id" /></el-form-item>
        <el-form-item label="名称"><el-input v-model="form.coupon_name" /></el-form-item>
        <el-form-item label="类型">
          <el-select v-model="form.type"><el-option label="满减" value="满减" /><el-option label="折扣券" value="折扣券" /></el-select>
        </el-form-item>
        <el-form-item label="门槛"><el-input-number v-model="form.threshold" :min="0" /></el-form-item>
        <el-form-item label="面额"><el-input-number v-model="form.discount" :min="0" /></el-form-item>
        <el-form-item label="范围"><el-input v-model="form.scope" /></el-form-item>
        <el-form-item label="状态">
          <el-select v-model="form.status"><el-option label="生效中" value="生效中" /><el-option label="已停用" value="已停用" /></el-select>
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
const form = ref({ coupon_id: '', coupon_name: '', type: '满减', threshold: 0, discount: 0, scope: '全场', status: '生效中' })

async function load() {
  loading.value = true
  try {
    const r = await http.get('/admin/coupon/list')
    list.value = r.data.items || []
  } catch (e) { ElMessage.error('加载失败') } finally { loading.value = false }
}
function openAdd() {
  editing.value = null
  form.value = { coupon_id: '', coupon_name: '', type: '满减', threshold: 0, discount: 0, scope: '全场', status: '生效中' }
  dialog.value = true
}
function openEdit(row) {
  editing.value = row
  form.value = { ...row }
  dialog.value = true
}
async function submit() {
  saving.value = true
  try {
    if (editing.value) {
      await http.put(`/admin/coupon/update/${editing.value.coupon_id}`, form.value)
      ElMessage.success('已更新')
    } else {
      await http.post('/admin/coupon/add', form.value)
      ElMessage.success('已新增')
    }
    dialog.value = false
    load()
  } catch (e) {
    ElMessage.error(e.response?.data?.message || '失败')
  } finally { saving.value = false }
}
async function del(row) {
  try {
    await ElMessageBox.confirm(`确认删除券 ${row.coupon_name}？`, '提示', { type: 'warning' })
  } catch (e) { return }
  try {
    await http.delete(`/admin/coupon/delete/${row.coupon_id}`)
    ElMessage.success('已删除')
    load()
  } catch (e) { ElMessage.error('删除失败') }
}
onMounted(load)
</script>
<style scoped>.page-title{font-size:20px;margin:0 0 6px}.desc{color:#888;font-size:13px;margin:0 0 12px}.toolbar{margin-bottom:12px}</style>
