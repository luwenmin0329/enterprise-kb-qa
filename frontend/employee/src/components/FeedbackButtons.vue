<template>
  <div class="fb-wrap">
    <span class="fb-label">回答质量：</span>
    <el-button-group>
      <el-button v-for="t in types" :key="t" size="small" :disabled="disabled || submitted === t"
                 :type="submitted === t ? 'success' : ''" @click="onSubmit(t)">
        {{ t === submitted ? '已反馈' : t }}
      </el-button>
    </el-button-group>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { submitFeedback } from '../api/admin'

// 反馈按钮组（SDD 3.1.2：正确/错误/部分有误）
const props = defineProps({
  chatId: { type: Number, required: true },
  disabled: { type: Boolean, default: false }
})

const types = ['正确', '部分有误', '错误']
const submitted = ref('')

async function onSubmit(type) {
  let reason = ''
  if (type !== '正确') {
    try {
      const { value } = await ElMessageBox.prompt('请说明问题（可选）', '反馈', {
        confirmButtonText: '提交',
        cancelButtonText: '取消',
        inputType: 'textarea'
      })
      reason = value || ''
    } catch (e) {
      return // 用户取消
    }
  }
  try {
    await submitFeedback({ chat_id: props.chatId, feedback_type: type, reason })
    submitted.value = type
    ElMessage.success('感谢反馈，我们会持续改进')
  } catch (e) {
    // 错误提示由拦截器处理
  }
}
</script>

<style scoped>
.fb-wrap { margin-top: 8px; font-size: 12px; }
.fb-label { color: #8a93a6; margin-right: 4px; }
</style>
