<template>
  <span class="conf-tag" :class="level">
    {{ levelText }} <span class="num">{{ confidence.toFixed(2) }}</span>
  </span>
  <span v-if="level === 'low'" class="conf-hint">建议人工复核</span>
</template>

<script setup>
// 置信度标签（SDD 14.1：ConfidenceTag.vue；阈值划分见 SDD 3.4.5）
const props = defineProps({
  confidence: { type: Number, default: 0 }
})

const level = props.confidence > 0.7 ? 'high' : (props.confidence >= 0.4 ? 'mid' : 'low')
const levelText = props.confidence > 0.7 ? '高置信' : (props.confidence >= 0.4 ? '中置信' : '低置信')
</script>

<style scoped>
.conf-tag {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  border-radius: 4px;
  padding: 1px 8px;
  margin-right: 6px;
}
.conf-tag.high { background: #e8f7ee; color: #1c9d55; }
.conf-tag.mid { background: #fff7e6; color: #ad6800; }
.conf-tag.low { background: #fdecec; color: #d03050; }
.conf-hint { font-size: 12px; color: #d03050; }
</style>
