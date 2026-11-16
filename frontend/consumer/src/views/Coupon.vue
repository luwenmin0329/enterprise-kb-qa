<template>
  <div class="coupon-page">
    <SubPageHeader title="优惠券" />

    <div class="coupon-list">
      <div v-for="c in coupons" :key="c.coupon_id" class="coupon-card" :style="{ borderColor: c.color }">
        <div class="coupon-left" :style="{ background: c.color }">
          <div class="amount">{{ c.amountText }}</div>
          <div class="condition">{{ c.condition }}</div>
        </div>
        <div class="coupon-right">
          <div class="scope">{{ c.scope }}</div>
          <div class="desc">{{ c.desc }}</div>
          <button
            class="get-btn"
            :style="{ background: claimed.has(c.coupon_id) ? '#c0c6d4' : c.color }"
            :disabled="claimed.has(c.coupon_id)"
            @click="claim(c)"
          >{{ claimed.has(c.coupon_id) ? '已领取' : '领取' }}</button>
        </div>
      </div>
    </div>
    <p class="tip">券数据来自后端 /api/shop/coupon/list（B 的 data/raw，仅生效中）；领取后落库，结算下单时自动可选抵扣（2026-09-18 修复）。</p>
  </div>
</template>

<script setup>
// 优惠券页：对接后端 /api/shop/coupon/list（B 的 data/raw 真实券批次，仅生效中）
// 后端不可用时降级本地演示券
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import SubPageHeader from '../components/SubPageHeader.vue'
import { fetchCoupons, claimCoupon, fetchMyCoupons } from '../api/shop'
import { coupons as localCoupons } from '../data/shop'

const claimed = reactive(new Set())
const coupons = ref([])

// 券面配色（B 数据不含前端样式字段，按序号取色）
const COUPON_COLOR = ['#1677ff', '#ff8a3d', '#1c9d55', '#7a5cff']

function mapCoupons(list) {
  return list.map((c, i) => {
    const color = COUPON_COLOR[i % COUPON_COLOR.length]
    const type = c.type === '免运费'
    return {
      ...c,
      color,
      amountText: type ? '免运费' : `¥${Math.round(c.discount)}`,
      condition: type ? (c.threshold > 0 ? `满${c.threshold}可用` : '无门槛') : `满${c.threshold}减${Math.round(c.discount)}`,
      scope: c.coupon_name || c.scope || '全场通用',
      desc: type ? (c.scope || '下单免运费') : (c.stackable ? '可叠加使用' : '不可叠加'),
    }
  })
}

onMounted(async () => {
  // 已领取标记与后端「我的券」对齐（2026-09-18 修复：领取落库，刷新后仍显示已领取）
  try {
    const mine = await fetchMyCoupons()
    for (const m of mine.items || []) claimed.add(m.coupon_id)
  } catch (e) { /* 未登录时忽略 */ }
  try {
    const data = await fetchCoupons()
    coupons.value = mapCoupons(data.items || [])
  } catch (e) {
    // 后端不可用 → 降级本地演示券（联调提示）
    console.warn('优惠券接口不可用，降级本地演示数据:', e?.message || e)
    coupons.value = localCoupons.map((c, i) => ({
      coupon_id: c.id, color: c.color, amountText: `¥${c.amount}`,
      condition: c.condition, scope: c.scope, desc: '下单结算时自动抵扣'
    }))
  }
})

async function claim(c) {
  if (claimed.has(c.coupon_id)) return
  // 2026-09-18 修复：领取调后端（落库），失败则保持未领取态
  try {
    await claimCoupon(c.coupon_id)
    claimed.add(c.coupon_id)
    ElMessage.success(`已领取 ${c.scope}`)
  } catch (e) {
    // 拦截器已提示（未登录/重复领取/已过期）
    if (e && e.code === 1002) return
  }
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
