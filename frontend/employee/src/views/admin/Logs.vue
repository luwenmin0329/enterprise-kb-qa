<template>
  <AdminNav>
    <h2 class="page-title">日志查看</h2>
    <p class="desc">日志分类：问答日志 / 越权日志 / 管理日志（SDD 8.4）。</p>

    <div class="toolbar">
      <el-radio-group v-model="filter" size="small" @change="reload">
        <el-radio-button value="">全部</el-radio-button>
        <el-radio-button value="chat">问答</el-radio-button>
        <el-radio-button value="unauthorized">越权</el-radio-button>
        <el-radio-button value="admin">管理</el-radio-button>
      </el-radio-group>
    </div>

    <el-table :data="logs" v-loading="loading" stripe size="small">
      <el-table-column prop="timestamp" label="时间" width="160" />
      <el-table-column label="类型" width="90">
        <template #default="{ row }">
          <el-tag size="small" :type="logTypeMap[row.log_type]">{{ logTypeMapName[row.log_type] }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="用户" width="110">
        <template #default="{ row }">{{ row.user_id || row.user_role || '-' }}</template>
      </el-table-column>
      <el-table-column label="内容" min-width="280">
        <template #default="{ row }">
          <template v-if="row.log_type === 'chat'">
            <div class="cell-q">问：{{ row.query }}</div>
            <div class="cell-a">答：{{ row.answer }}</div>
            <div class="cell-meta">置信度 {{ row.confidence }} · 工具 {{ (row.tools_called || []).join(', ') || '-' }}</div>
          </template>
          <template v-else-if="row.log_type === 'unauthorized'">
            <span>越权访问资源 {{ row.resource }}（{{ row.chunk_id }}）allowed={{ (row.allowed_roles || []).join(',') }}</span>
          </template>
          <template v-else>
            <span>{{ row.action }}：{{ row.detail }}</span>
          </template>
        </template>
      </el-table-column>
    </el-table>

    <el-pagination class="pager" layout="prev, pager, next, total" :total="total"
                   :page-size="size" :current-page="page" @current-change="load" />
  </AdminNav>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import AdminNav from '../../components/AdminNav.vue'
import { fetchLogs } from '../../api/admin'

const logs = ref([])
const total = ref(0)
const page = ref(1)
const size = ref(20)
const filter = ref('')
const loading = ref(false)

const logTypeMap = { chat: 'primary', unauthorized: 'danger', admin: 'warning' }
const logTypeMapName = { chat: '问答', unauthorized: '越权', admin: '管理' }

async function load(p = 1) {
  page.value = p
  loading.value = true
  try {
    const res = await fetchLogs({ page: p, size: size.value, filters: filter.value })
    logs.value = res.data.log_list
    total.value = res.data.total
  } finally {
    loading.value = false
  }
}

function reload() {
  load(1)
}

onMounted(() => load())
</script>

<style scoped>
.page-title { margin: 0 0 8px; font-size: 18px; }
.desc { color: #8a93a6; font-size: 13px; margin-bottom: 16px; }
.toolbar { margin-bottom: 12px; }
.cell-q { font-weight: 600; color: #2c3a5c; }
.cell-a { color: #555; margin: 2px 0; }
.cell-meta { font-size: 12px; color: #9aa3b5; }
.pager { margin-top: 14px; justify-content: flex-end; }
</style>
