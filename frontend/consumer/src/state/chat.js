// 全局聊天窗可见状态（App.vue 与各页面共享，2026-09-17）
// 背景：Mall.vue「问AI」按钮此前在模板里直接赋值 chatVisible，但该变量只在 App.vue 局部定义，
// 页面组件访问不到 → 点击无反应。现提升为模块级单例 ref，页面通过方法打开聊天窗。
import { ref } from 'vue'

/** 聊天窗是否可见（App.vue 的 ChatBall/ChatWindow 通过 v-model:visible 绑定） */
export const chatVisible = ref(false)

/** 打开全局聊天窗（供各页面按钮调用） */
export function openChat() {
  chatVisible.value = true
}

/** 关闭全局聊天窗 */
export function closeChat() {
  chatVisible.value = false
}
