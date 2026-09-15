<template>
  <AdminNav>
    <div class="head">
      <h2 class="page-title">知识库管理</h2>
      <el-button type="primary" @click="openUpload">上传文档</el-button>
    </div>

    <!-- 文档列表（SDD 3.1.3：文档管理表格） -->
    <el-table :data="docs" v-loading="loading" stripe>
      <el-table-column prop="doc_id" label="文档ID" width="110" />
      <el-table-column prop="title" label="标题" min-width="180" />
      <el-table-column prop="source" label="来源" width="180" />
      <el-table-column prop="version" label="版本" width="80" />
      <el-table-column label="允许角色" min-width="160">
        <template #default="{ row }">
          <el-tag v-for="r in row.allowed_roles" :key="r" size="small" style="margin-right:4px">{{ r }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="endpoint" label="所属端" width="90" />
      <el-table-column label="状态" width="80">
        <template #default="{ row }">
          <el-tag :type="row.is_active ? 'success' : 'info'" size="small">{{ row.is_active ? '有效' : '失效' }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="updated_at" label="更新时间" width="110" />
      <el-table-column label="操作" width="150" fixed="right">
        <template #default="{ row }">
          <el-button size="small" text type="primary" :disabled="!row.is_active" @click="openUpdate(row)">更新</el-button>
          <el-button size="small" text type="danger" :disabled="!row.is_active" @click="invalidate(row)">失效</el-button>
        </template>
      </el-table-column>
    </el-table>
    <el-pagination class="pager" layout="prev, pager, next, total" :total="total"
                   :page-size="size" :current-page="page" @current-change="load" />

    <!-- 上传/更新对话框 -->
    <el-dialog v-model="dialog.show" :title="dialog.mode === 'upload' ? '上传文档' : `更新文档（${dialog.docId}）`" width="480px">
      <el-form label-width="90px">
        <el-form-item label="文件">
          <el-upload :auto-upload="false" :limit="1" accept=".txt,.md"
                     :on-change="onFileChange" :file-list="dialog.files">
            <el-button>选择文件（txt/md）</el-button>
          </el-upload>
        </el-form-item>
        <el-form-item v-if="dialog.mode === 'upload'" label="允许角色">
          <el-select v-model="dialog.allowedRoles" multiple placeholder="选择角色">
            <el-option label="客服" value="客服" /><el-option label="运营" value="运营" />
            <el-option label="新人" value="新人" /><el-option label="管理员" value="管理员" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="dialog.mode === 'upload'" label="所属端">
          <el-select v-model="dialog.endpoint">
            <el-option label="employee" value="employee" /><el-option label="consumer" value="consumer" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialog.show = false">取消</el-button>
        <el-button type="primary" :disabled="!dialog.file" @click="submit">提交</el-button>
      </template>
    </el-dialog>
  </AdminNav>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import AdminNav from '../../components/AdminNav.vue'
import { invalidateDoc, listDocs, updateDoc, uploadDoc } from '../../api/admin'

const docs = ref([])
const total = ref(0)
const page = ref(1)
const size = ref(20)
const loading = ref(false)

const dialog = reactive({
  show: false, mode: 'upload', docId: '', allowedRoles: ['客服', '管理员'],
  endpoint: 'employee', file: null, files: []
})

async function load(p = 1) {
  page.value = p
  loading.value = true
  try {
    const res = await listDocs(p, size.value)
    docs.value = res.data.doc_list
    total.value = res.data.total
  } finally {
    loading.value = false
  }
}

function openUpload() {
  Object.assign(dialog, { show: true, mode: 'upload', docId: '', file: null, files: [], allowedRoles: ['客服', '管理员'], endpoint: 'employee' })
}

function openUpdate(row) {
  Object.assign(dialog, { show: true, mode: 'update', docId: row.doc_id, file: null, files: [] })
}

function onFileChange(file) {
  dialog.file = file.raw
}

async function submit() {
  if (!dialog.file) return
  const fd = new FormData()
  fd.append('file', dialog.file)
  try {
    if (dialog.mode === 'upload') {
      fd.append('allowed_roles', dialog.allowedRoles.join(','))
      fd.append('endpoint', dialog.endpoint)
      await uploadDoc(fd)
      ElMessage.success('上传成功（Demo：仅登记元数据，向量化待 RAG 联调）')
    } else {
      await updateDoc(dialog.docId, fd)
      ElMessage.success('更新成功')
    }
    dialog.show = false
    load(page.value)
  } catch (e) { /* 拦截器已提示 */ }
}

async function invalidate(row) {
  try {
    await ElMessageBox.confirm(`确认将文档「${row.title}」标记为失效？失效后检索自动排除。`, '提示', { type: 'warning' })
  } catch (e) { return }
  try {
    await invalidateDoc(row.doc_id)
    ElMessage.success('已标记失效')
    load(page.value)
  } catch (e) { /* 忽略 */ }
}

onMounted(() => load())
</script>

<style scoped>
.head { display: flex; align-items: center; justify-content: space-between; }
.page-title { margin: 0 0 16px; font-size: 18px; }
.pager { margin-top: 14px; justify-content: flex-end; }
</style>
