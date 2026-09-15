<template>
  <div class="coupon-page">
    <SubPageHeader title="优惠券" />

    <div class="coupon-list">
      <div v-for="c in coupons" :key="c.id" class="coupon-card" :style="{ borderColor: c.color }">
        <div class="coupon-left" :style="{ background: c.color }">
          <div class="amount">¥{{ c.amount }}</div>
          <div class="condition">{{ c.condition }}</div>
        </div>
        <div class="coupon-right">
          <div class="scope">{{ c.scope }}</div>
          <div class="desc">下单结算时自动抵扣</div>
          <button
            class="get-btn"
            :style="{ background: claimed.has(c.id) ? '#c0c6d4' : c.color }"
            :disabled="claimed.has(c.id)"
            @click="claim(c)"
          >{{ claimed.has(c.id) ? '已领取' : '领取' }}</button>
        </div>
      </div>
    </div>
    <p class="tip">演示数据：优惠券领取后仅前端标记，结算功能待接入支付流程。</p>
  </div>
</template>

<script setup>
// 优惠券页（演示数据）
import { reactive } from 'vue'
import { ElMessage } from 'element-plus'
import SubPageHeader from '../components/SubPageHeader.vue'
import { coupons } from '../data/shop'

const claimed = reactive(new Set())

function claim(c) {
  claimed.add(c.id)
  ElMessage.success(`已领取 ¥${c.amount} ${c.scope} 优惠券`)
}
</script>

<style scoped>
.coupon-page { min-height: 100vh; background: #f5f6fa; padding-bottom: 32px; }
.coupon-list {
  max-width: 640px;
  margin: 18px auto 0;
  padding: 0 16px;
  display: grid;
  gap: 14px;
}
.coupon-card {
  display: flex;
  background: #fff;
  border-radius: 12px;
  overflow: hidden;
  border: 1px solid;
  box-shadow: 0 2px 10px rgba(31, 45, 61, 0.05);
}
.coupon-left {
  width: 120px;
  flex-shrink: 0;
  color: #fff;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
}
.amount { font-size: 26px; font-weight: 700; }
.condition { font-size: 12px; opacity: 0.92; }
.coupon-right {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 16px;
}
.scope { font-size: 15px; font-weight: 600; color: #1f2d3d; }
.desc { font-size: 12px; color: #9aa3b5; margin-top: 4px; }
.get-btn {
  height: 30px;
  padding: 0 18px;
  border: none;
  border-radius: 15px;
  color: #fff;
  font-size: 12px;
  cursor: pointer;
}
.get-btn:disabled { cursor: not-allowed; }
.tip { text-align: center; font-size: 12px; color: #9aa3b5; margin-top: 20px; }
</style>
