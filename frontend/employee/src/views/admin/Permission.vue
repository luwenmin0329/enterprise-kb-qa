<template>
  <AdminNav>
    <h2 class="page-title">权限配置</h2>
    <p class="desc">角色-资源映射（SDD 3.5.2）。修改实时生效并记录变更日志（SDD 3.5.4）。</p>

    <el-table :data="roles" v-loading="loading" stripe>
      <el-table-column prop="role_id" label="角色ID" width="90" />
      <el-table-column prop="role_name" label="角色" width="100" />
      <el-table-column prop="description" label="说明" min-width="200" />
      <el-table-column label="可访问资源" min-width="260">
        <template #default="{ row }">
          <el-tag v-for="r in row.allowed_resources" :key="r" size="small" type="info" style="margin:2px 4px 2px 0">
            {{ r }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="100" fixed="right">
        <template #default="{ row }">
          <el-button size="small" text type="primary" @click="openEdit(row)">编辑</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="dialog.show" :title="`编辑角色权限：${dialog.role ? dialog.role.role_name : ''}`" width="520px">
      <p class="desc">资源清单来自 SDD 3.5.2 角色-资源映射表；勾选后保存即生效。</p>
      <el-checkbox-group v-model="dialog.selected">
        <el-checkbox v-for="r in allResources" :key="r" :label="r" style="width: 33%; margin: 6px 0" />
      </el-checkbox-group>
      <template #footer>
        <el-button @click="dialog.show = false">取消</el-button>
        <el-button type="primary" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </AdminNav>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import AdminNav from '../../components/AdminNav.vue'
import { listRoles, updateRole } from '../../api/admin'

const roles = ref([])
const loading = ref(false)
const dialog = reactive({ show: false, role: null, selected: [] })

// 资源清单（SDD 3.5.2；TODO(联调): 后端提供资源字典接口后改为动态获取）
const allResources = [
  'after_sales_sop', 'platform_rules', 'coupon_rules', 'coupon_config',
  'ticket_public', 'ticket_sensitive', 'operation_review',
  'training_manual', 'product_data', 'redemption_stats'
]

async function load() {
  loading.value = true
  try {
    const res = await listRoles()
    roles.value = res.data.role_list
  } finally {
    loading.value = false
  }
}

function openEdit(row) {
  dialog.role = row
  dialog.selected = [...row.allowed_resources]
  dialog.show = true
}

async function save() {
  try {
    await updateRole(dialog.role.role_id, dialog.selected)
    ElMessage.success('权限已更新')
    dialog.show = false
    load()
  } catch (e) { /* 拦截器已提示 */ }
}

onMounted(load)
</script>

<style scoped>
.page-title { margin: 0 0 8px; font-size: 18px; }
.desc { color: #8a93a6; font-size: 13px; margin-bottom: 16px; }
</style>
