<template>
  <AdminNav>
    <h2 class="page-title">管理订单</h2>
    <p class="desc">全部订单（按时间倒序），可改状态/删除。</p>
    <el-table :data="list" v-loading="loading" stripe size="small">
      <el-table-column prop="order_id" label="订单号" width="170" />
      <el-table-column label="用户" width="120">
        <template #default="{ row }">{{ row.username }}<div style="color:#999;font-size:11px">{{ row.consumer_id }}</div></template>
      </el-table-column>
      <el-table-column label="商品" min-width="180">
        <template #default="{ row }">
          <div v-for="(it,i) in row.items" :key="i" style="font-size:12px">· {{ it.name }} ×{{ it.qty }}</div>
        </template>
      </el-table-column>
      <el-table-column prop="total_amount" label="金额" width="90">
        <template #default="{ row }">¥{{ row.total_amount }}</template>
      </el-table-column>
      <el-table-column label="状态" width="110">
        <template #default="{ row }">
          <el-select v-model="row.status" size="small" style="width:90px" @change="changeStatus(row)">
            <el-option label="待支付" value="pending" />
            <el-option label="已支付" value="paid" />
            <el-option label="已取消" value="cancelled" />
          </el-select>
        </template>
      </el-table-column>
      <el-table-column label="收货" min-width="140">
        <template #default="{ row }">{{ row.receiver }} · {{ row.address_text }}</template>
      </el-table-column>
      <el-table-column label="操作" width="80">
        <template #default="{ row }">
          <el-button size="small" link type="danger" @click="del(row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>
  </AdminNav>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import http from '../../api/request'
import AdminNav from '../../components/AdminNav.vue'

const list = ref([])
const loading = ref(false)
async function load() {
  loading.value = true
  try {
    const r = await http.get('/admin/order/list', { params: { page: 1, page_size: 50 } })
    list.value = r.data.items || []
  } catch (e) { ElMessage.error('加载失败') } finally { loading.value = false }
}
async function changeStatus(row) {
  try {
    await http.put(`/admin/order/status/${row.order_id}`, { status: row.status })
    ElMessage.success('状态已更新')
    load()
  } catch (e) { ElMessage.error('更新失败'); load() }
}
async function del(row) {
  try {
    await ElMessageBox.confirm(`确认删除订单 ${row.order_id}？`, '提示', { type: 'warning' })
  } catch (e) { return }
  try {
    await http.delete(`/admin/order/delete/${row.order_id}`)
    ElMessage.success('已删除')
    load()
  } catch (e) { ElMessage.error('删除失败') }
}
onMounted(load)
</script>
<style scoped>.page-title{font-size:20px;margin:0 0 6px}.desc{color:#888;font-size:13px;margin:0 0 12px}</style>
