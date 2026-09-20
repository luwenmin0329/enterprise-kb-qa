<template>
  <AdminNav>
    <div class="head">
      <h2 class="page-title">知识库管理</h2>
      <div>
        <el-button @click="rebuilding = true; rebuildIndex()" :loading="rebuilding">重建向量索引</el-button>
      </div>
    </div>

    <el-tabs v-model="tab">
      <el-tab-pane label="文档文件" name="files">
        <div class="toolbar">
          <el-input v-model="keyword" placeholder="搜索文件名..." size="small" style="width:240px" clearable />
        </div>
        <el-table :data="filteredFiles" v-loading="loading" stripe size="small" max-height="600">
          <el-table-column prop="category" label="分类" width="140" />
          <el-table-column prop="name" label="文件名" min-width="280" />
          <el-table-column label="大小" width="90">
            <template #default="{ row }">{{ (row.size/1024).toFixed(1) }} KB</template>
          </el-table-column>
          <el-table-column label="操作" width="100">
            <template #default="{ row }">
              <el-button size="small" link type="primary" @click="viewContent(row)">查看内容</el-button>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>

      <el-tab-pane label="元数据列表" name="meta">
        <el-table :data="docs" v-loading="loading" stripe size="small">
          <el-table-column prop="doc_id" label="文档ID" width="110" />
          <el-table-column prop="title" label="标题" min-width="200" />
          <el-table-column prop="source" label="来源" width="180" />
          <el-table-column prop="version" label="版本" width="80" />
          <el-table-column label="状态" width="80">
            <template #default="{ row }">
              <el-tag :type="row.is_active ? 'success' : 'info'" size="small">{{ row.is_active ? '有效' : '失效' }}</el-tag>
            </template>
          </el-table-column>
        </el-table>
      </el-tab-pane>
    </el-tabs>

    <el-dialog v-model="contentDialog" :title="currentFile?.name || '文档内容'" width="780px" top="5vh">
      <div class="meta-row">分类：{{ currentFile?.category }} · 路径：{{ currentFile?.path }}</div>
      <pre class="content-box">{{ fileContent }}</pre>
    </el-dialog>
  </AdminNav>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import AdminNav from '../../components/AdminNav.vue'
import http from '../../api/request'

const tab = ref('files')
const files = ref([])
const docs = ref([])
const loading = ref(false)
const keyword = ref('')
const contentDialog = ref(false)
const currentFile = ref(null)
const fileContent = ref('')
const rebuilding = ref(false)

const filteredFiles = computed(() => {
  if (!keyword.value) return files.value
  return files.value.filter(f => f.name.toLowerCase().includes(keyword.value.toLowerCase()))
})

async function loadFiles() {
  loading.value = true
  try {
    const r = await http.get('/admin/knowledge/files')
    files.value = r.data.items || []
  } catch (e) { ElMessage.error('加载失败') } finally { loading.value = false }
}

async function viewContent(row) {
  currentFile.value = row
  fileContent.value = '加载中...'
  contentDialog.value = true
  try {
    const r = await http.get('/admin/knowledge/file-content', { params: { path: row.path } })
    fileContent.value = r.data.content
  } catch (e) {
    fileContent.value = '加载失败'
  }
}

async function rebuildIndex() {
  rebuilding.value = true
  try {
    const r = await http.post('/admin/knowledge/rebuild')
    ElMessage.success(`索引已重建：${r.data.docs} 篇文档`)
  } catch (e) {
    ElMessage.error('重建失败')
  } finally {
    rebuilding.value = false
  }
}

onMounted(() => {
  loadFiles()
})
</script>

<style scoped>
.head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px; }
.page-title { margin: 0; font-size: 18px; }
.toolbar { margin-bottom: 10px; }
.meta-row { color: #888; font-size: 12px; margin-bottom: 8px; }
.content-box {
  background: #f8f9fa; padding: 14px; border-radius: 6px;
  max-height: 60vh; overflow: auto; font-size: 13px; line-height: 1.6;
  white-space: pre-wrap; word-break: break-all;
}
</style>
