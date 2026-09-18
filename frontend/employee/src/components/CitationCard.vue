<template>
  <div class="citation-wrap">
    <div class="cite-title">📎 引用来源（{{ references.length }}）</div>
    <div v-for="(ref, i) in references" :key="i" class="cite-card" @click="showDetail(ref)">
      <div class="cite-main">
        <span class="cite-type">{{ ref.doc_id ? '文档' : '工单' }}</span>
        <span class="cite-text">{{ ref.doc_id || ref.ticket_id }}</span>
        <span v-if="ref.version" class="cite-ver">v{{ ref.version }}</span>
      </div>
      <div class="cite-sub">{{ ref.source || ref.solution }}</div>
    </div>
  </div>
</template>

<script setup>
import { ElMessageBox } from 'element-plus'

// 引用来源卡片（SDD 14.1：CitationCard.vue；可点击查看详情）
defineProps({
  references: { type: Array, default: () => [] }
})

function showDetail(ref) {
  // TODO(联调): RAG 接入后，此处可点击查看原文片段（调知识库文档内容接口）
  const lines = Object.entries(ref).map(([k, v]) => `${k}: ${v}`)
  ElMessageBox.alert(lines.join('\n'), '引用详情', { confirmButtonText: '知道了' })
}
</script>

<style scoped>
.citation-wrap { margin-top: 8px; }
.cite-title { font-size: 12px; color: #8a93a6; margin-bottom: 6px; }
.cite-card {
  background: #f5f8ff;
  border: 1px solid #dbe6ff;
  border-radius: 8px;
  padding: 6px 10px;
  margin-bottom: 6px;
  cursor: pointer;
  transition: background 0.2s;
}
.cite-card:hover { background: #eaf1ff; }
.cite-main { display: flex; align-items: center; gap: 8px; }
.cite-type {
  font-size: 11px;
  background: #1677ff;
  color: #fff;
  border-radius: 4px;
  padding: 1px 6px;
}
.cite-text { font-size: 13px; font-weight: 600; color: #2c3a5c; }
.cite-ver { font-size: 12px; color: #1677ff; }
.cite-sub { font-size: 12px; color: #8a93a6; margin-top: 2px; }
</style>
