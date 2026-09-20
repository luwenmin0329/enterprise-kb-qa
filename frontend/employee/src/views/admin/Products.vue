<template>
  <AdminNav>
    <h2 class="page-title">管理商品</h2>
    <p class="desc">商品增删改查（data/raw/products/products.json）。</p>
    <div class="toolbar">
      <el-button type="primary" size="small" @click="openAdd">+ 新增商品</el-button>
    </div>
    <el-table :data="list" v-loading="loading" stripe size="small">
      <el-table-column prop="product_id" label="编号" width="90" />
      <el-table-column label="商品" min-width="200">
        <template #default="{ row }">
          <div style="display:flex;align-items:center;gap:8px">
            <img v-if="row.image_url" :src="imgBase + row.image_url" style="width:36px;height:36px;object-fit:cover;border-radius:4px" />
            <span>{{ row.name }}</span>
          </div>
        </template>
      </el-table-column>
      <el-table-column label="价格" width="90">
        <template #default="{ row }">¥{{ row.price }}</template>
      </el-table-column>
      <el-table-column prop="category" label="分类" width="110" />
      <el-table-column prop="stock" label="库存" width="70" />
      <el-table-column label="操作" width="130">
        <template #default="{ row }">
          <el-button size="small" link type="primary" @click="openEdit(row)">编辑</el-button>
          <el-button size="small" link type="danger" @click="del(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialog" :title="editing ? '编辑商品' : '新增商品'" width="520px">
      <el-form :model="form" label-width="80px" size="small">
        <el-form-item label="编号" v-if="!editing"><el-input v-model="form.product_id" /></el-form-item>
        <el-form-item label="名称"><el-input v-model="form.name" /></el-form-item>
        <el-form-item label="价格"><el-input-number v-model="form.price" :min="0" :precision="2" /></el-form-item>
        <el-form-item label="分类"><el-input v-model="form.category" /></el-form-item>
        <el-form-item label="规格"><el-input v-model="form.spec" /></el-form-item>
        <el-form-item label="库存"><el-input-number v-model="form.stock" :min="0" /></el-form-item>
        <el-form-item label="图片"><el-input v-model="form.image_url" placeholder="images/P0021.jpg" /></el-form-item>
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
const imgBase = '/api/shop/'
const form = ref({ product_id: '', name: '', price: 0, category: '', spec: '', image_url: '', stock: 100 })

async function load() {
  loading.value = true
  try {
    const r = await http.get('/admin/product/list')
    list.value = r.data.items || []
  } catch (e) { ElMessage.error('加载失败') } finally { loading.value = false }
}
function openAdd() {
  editing.value = null
  form.value = { product_id: '', name: '', price: 0, category: '', spec: '', image_url: '', stock: 100 }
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
      await http.put(`/admin/product/update/${editing.value.product_id}`, form.value)
      ElMessage.success('已更新')
    } else {
      await http.post('/admin/product/add', form.value)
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
    await ElMessageBox.confirm(`确认删除商品 ${row.name}？`, '提示', { type: 'warning' })
  } catch (e) { return }
  try {
    await http.delete(`/admin/product/delete/${row.product_id}`)
    ElMessage.success('已删除')
    load()
  } catch (e) { ElMessage.error('删除失败') }
}
onMounted(load)
</script>
<style scoped>.page-title{font-size:20px;margin:0 0 6px}.desc{color:#888;font-size:13px;margin:0 0 12px}.toolbar{margin-bottom:12px}</style>
