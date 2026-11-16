<template>
  <div class="checkout-page">
    <SubPageHeader title="确认订单" />

    <div v-if="payableItems.length" class="checkout-body">
      <!-- 收货地址 -->
      <div class="card">
        <div class="card-head">
          <span class="card-title">收货地址</span>
          <router-link to="/address" class="manage">管理地址</router-link>
        </div>
        <template v-if="addresses.length">
          <div v-for="a in addresses" :key="a.address_id" class="addr-item"
               :class="{ on: selectedId === a.address_id }" @click="selectedId = a.address_id">
            <span class="radio" :class="{ on: selectedId === a.address_id }"></span>
            <div class="addr-info">
              <div class="row1">
                <span class="name">{{ a.receiver }}</span>
                <span class="phone">{{ a.phone }}</span>
                <el-tag v-if="a.is_default" size="small" type="success">默认</el-tag>
              </div>
              <div class="full">{{ a.full }}</div>
            </div>
          </div>
        </template>
        <div v-else class="no-addr">
          <p>还没有收货地址，请先新增</p>
          <router-link to="/address" class="go-addr">＋ 新增地址</router-link>
        </div>
      </div>

      <!-- 商品清单 -->
      <div class="card">
        <div class="card-title">商品清单</div>
        <div v-for="(g, i) in payableItems" :key="g.id" class="goods-row">
          <div class="thumb" :style="{ background: '#eef2f8' }">
            <img v-if="g.image_url" :src="g.image_url" class="thumb-img" alt="" @error="g.image_url = ''" />
            <template v-else>{{ g.name.slice(0, 1) }}</template>
          </div>
          <div class="goods-info">
            <div class="gname">{{ g.name }}</div>
            <div class="gmeta">{{ g.category }} × {{ g.qty }}</div>
          </div>
          <div class="gprice">¥{{ (g.price * g.qty).toLocaleString() }}</div>
        </div>
        <div v-if="blockedCount > 0" class="blocked-tip">
          另有 {{ blockedCount }} 件演示商品暂不支持在线下单，请回购物车移除
        </div>
      </div>

      <!-- 优惠券（2026-09-18 修复：已领券可选，下单抵扣） -->
      <div class="card">
        <div class="card-title">优惠券</div>
        <template v-if="myCoupons.length">
          <div v-for="cp in myCoupons" :key="cp.coupon_id" class="coupon-item"
               :class="{ on: selectedCouponId === cp.coupon_id }" @click="selectCoupon(cp)">
            <span class="radio" :class="{ on: selectedCouponId === cp.coupon_id }"></span>
            <div class="coupon-info">
              <div class="cname">{{ couponText(cp) }}</div>
              <div class="cdesc">{{ cp.coupon_name || cp.scope || '优惠券' }}</div>
            </div>
            <span class="cdiscount" v-if="selectedCouponId === cp.coupon_id">-¥{{ couponDiscount.toFixed(2) }}</span>
          </div>
        </template>
        <div v-else class="no-coupon">
          暂无可用优惠券（可在「优惠券」页领取，满额券需满足门槛）
          <router-link to="/coupon" class="go-coupon">去领券</router-link>
        </div>
      </div>

      <!-- 备注 -->
      <div class="card">
        <div class="card-title">订单备注</div>
        <el-input v-model="remark" type="textarea" :rows="2" maxlength="100" show-word-limit
                  placeholder="选填：给商家留言（如配送时间要求）" />
      </div>

      <!-- 提交栏 -->
      <div class="submit-bar">
        <span class="summary">共 {{ payableItems.length }} 种 / {{ totalQty }} 件
          <template v-if="couponDiscount > 0">，券减 <b class="discount">¥{{ couponDiscount.toFixed(2) }}</b></template>，合计
          <b class="amount">¥{{ payAmount.toLocaleString() }}</b></span>
        <button class="submit" :disabled="!selectedId || submitting" @click="submit">
          {{ submitting ? '提交中…' : '提交订单' }}
        </button>
      </div>
    </div>

    <!-- 无可结算商品 -->
    <div v-else class="empty">
      <p>购物车中没有可结算的后端商品</p>
      <p class="muted">商城商品（P0001~P0020）可直接下单；本地演示商品请先移除</p>
      <button class="go-shop" @click="$router.push('/')">去商城逛逛</button>
    </div>
  </div>
</template>

<script setup>
// 确认订单 / 结算页（C 侧 Demo，2026-09-15）：
// 购物车 → 选地址 → 创建订单（pending）→ 模拟支付（paid）→ 跳订单详情
// 仅后端商品（id 形如 P000x）可下单；本地演示商品在结算页过滤并提示
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import SubPageHeader from '../components/SubPageHeader.vue'
import { cartItems, cartTotal } from '../data/shop'
import { createOrder, fetchAddresses, fetchMyCoupons, payOrder } from '../api/shop'

const router = useRouter()
const addresses = ref([])
const selectedId = ref(null)
const remark = ref('')
const submitting = ref(false)

// 优惠券（2026-09-18 修复）：我的已领券 + 选中券 + 前端抵扣预览
const myCoupons = ref([])
const selectedCouponId = ref('')

// 可结算商品 = 购物车中 id 以 P 开头（B 商品）的条目
// 注意：cartItems 是 reactive 数组（data/shop.js 导出），直接 .filter，无 .value
const payableItems = computed(() => cartItems.filter((it) => /^P\d+$/.test(it.id)))
const blockedCount = computed(() => cartItems.length - payableItems.value.length)
const totalQty = computed(() => payableItems.value.reduce((s, it) => s + it.qty, 0))
const totalAmount = computed(() => payableItems.value.reduce((s, it) => s + it.price * it.qty, 0))

/** 券抵扣金额（与后端 _coupon_discount 一致：满减/折扣/免运费） */
function discountOf(cp, total) {
  const type = cp.type || '满减'
  const d = Number(cp.discount) || 0
  if (type === '折扣' && d > 0 && d < 1) return Math.round(total * (1 - d) * 100) / 100
  return Math.min(d, total)
}
const couponDiscount = computed(() => {
  const cp = myCoupons.value.find((c) => c.coupon_id === selectedCouponId.value)
  if (!cp) return 0
  const total = totalAmount.value
  if (total < Number(cp.threshold || 0)) return 0
  return discountOf(cp, total)
})
const payAmount = computed(() => Math.max(totalAmount.value - couponDiscount.value, 0))

function couponText(cp) {
  const type = cp.type || '满减'
  const threshold = Number(cp.threshold || 0)
  const d = Number(cp.discount || 0)
  if (type === '免运费') return threshold > 0 ? `满${threshold}免运费` : '免运费'
  if (type === '折扣' && d < 1) return threshold > 0 ? `满${threshold}享${d * 10}折` : `${d * 10}折`
  return threshold > 0 ? `满${threshold}减${d}` : `立减${d}元`
}

function selectCoupon(cp) {
  // 未满足门槛的券不可选
  if (totalAmount.value < Number(cp.threshold || 0)) {
    ElMessage.warning(`需满 ${cp.threshold} 元可用`)
    return
  }
  selectedCouponId.value = selectedCouponId.value === cp.coupon_id ? '' : cp.coupon_id
}

onMounted(async () => {
  try {
    const data = await fetchAddresses()
    addresses.value = data.items || []
    const def = addresses.value.find((a) => a.is_default)
    selectedId.value = def ? def.address_id : (addresses.value[0]?.address_id || null)
  } catch (e) { /* 拦截器已提示 */ }
  // 已领优惠券（未登录/失败时忽略，不影响下单）
  try {
    const mine = await fetchMyCoupons()
    myCoupons.value = mine.items || []
  } catch (e) { /* 忽略 */ }
})

async function submit() {
  if (!selectedId.value) {
    ElMessage.warning('请先选择收货地址')
    return
  }
  submitting.value = true
  try {
    // 1) 创建订单（价格以后端 B 商品数据为准；优惠券抵扣由后端校验）
    const order = await createOrder({
      address_id: selectedId.value,
      coupon_id: selectedCouponId.value || undefined,
      remark: remark.value.trim(),
      items: payableItems.value.map((it) => ({ goods_id: it.id, qty: it.qty }))
    })
    // 2) 模拟支付确认
    try {
      await ElMessageBox.confirm(
        `订单 ${order.order_id} 已创建，应付 ¥${order.total_amount.toLocaleString()}。立即模拟支付？`,
        '模拟支付', { type: 'info', confirmButtonText: '立即支付', cancelButtonText: '稍后支付' }
      )
      await payOrder(order.order_id)
      ElMessage.success('支付成功！')
    } catch (e) {
      ElMessage.info('已保留订单，可在「我的订单」中继续支付')
    }
    router.replace(`/order/${order.order_id}`)
  } catch (e) {
    // 拦截器已提示（商品不存在 / 地址失效等）
  } finally {
    submitting.value = false
  }
}
</script>

<style scoped>
.checkout-page { min-height: 100vh; background: #f5f6fa; padding-bottom: 100px; }
.checkout-body { max-width: 640px; margin: 16px auto 0; padding: 0 16px; }
.card { background: #fff; border-radius: 12px; border: 1px solid #eef0f5; padding: 16px; margin-bottom: 12px; }
.card-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
.card-title { font-size: 14px; font-weight: 700; color: #1f2d3d; }
.manage { font-size: 13px; color: #1677ff; }
.addr-item {
  display: flex;
  gap: 10px;
  align-items: flex-start;
  padding: 10px 12px;
  border: 1px solid #eef0f5;
  border-radius: 10px;
  margin-bottom: 8px;
  cursor: pointer;
}
.addr-item.on { border-color: #1677ff; background: #f7fbff; }
.radio {
  width: 16px;
  height: 16px;
  border-radius: 50%;
  border: 2px solid #c0c6d4;
  margin-top: 3px;
  flex-shrink: 0;
}
.radio.on { border-color: #1677ff; background: radial-gradient(circle, #1677ff 40%, #fff 42%); }
.addr-info { flex: 1; min-width: 0; }
.row1 { display: flex; align-items: center; gap: 10px; }
.name { font-size: 14px; font-weight: 700; color: #1f2d3d; }
.phone { font-size: 13px; color: #7a8699; }
.full { font-size: 13px; color: #4b5565; margin-top: 4px; line-height: 1.5; }
.no-addr { text-align: center; color: #9aa3b5; font-size: 13px; padding: 12px 0; }
.go-addr { color: #1677ff; font-size: 13px; }
.goods-row { display: flex; align-items: center; gap: 12px; padding: 8px 0; border-top: 1px dashed #f2f4f8; }
.goods-row:first-of-type { border-top: none; }
.thumb {
  width: 52px;
  height: 52px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 18px;
  font-weight: 700;
  color: #fff;
  overflow: hidden;
  flex-shrink: 0;
}
.thumb-img { width: 100%; height: 100%; object-fit: cover; }
.goods-info { flex: 1; min-width: 0; }
.gname { font-size: 13px; color: #2b3648; }
.gmeta { font-size: 12px; color: #9aa3b5; margin-top: 3px; }
.gprice { font-size: 14px; color: #2b3648; }
.blocked-tip {
  margin-top: 10px;
  font-size: 12px;
  color: #ad6800;
  background: #fff7e6;
  border-radius: 6px;
  padding: 8px 10px;
}
.coupon-item {
  display: flex;
  gap: 10px;
  align-items: center;
  padding: 10px 12px;
  border: 1px solid #eef0f5;
  border-radius: 10px;
  margin-bottom: 8px;
  cursor: pointer;
}
.coupon-item.on { border-color: #ff8a3d; background: #fff8f0; }
.coupon-info { flex: 1; min-width: 0; }
.cname { font-size: 14px; font-weight: 700; color: #ff8a3d; }
.cdesc { font-size: 12px; color: #9aa3b5; margin-top: 2px; }
.cdiscount { font-size: 14px; font-weight: 700; color: #e5484d; }
.no-coupon { font-size: 13px; color: #9aa3b5; padding: 6px 0; }
.go-coupon { color: #1677ff; font-size: 13px; margin-left: 8px; }
.discount { color: #e5484d; font-size: 14px; }
.submit-bar {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 24px;
  background: #fff;
  border-top: 1px solid #eef0f5;
  max-width: 640px;
  margin: 0 auto;
}
.summary { font-size: 13px; color: #4b5565; }
.amount { font-size: 20px; color: #e5484d; }
.submit {
  height: 38px;
  padding: 0 32px;
  border: none;
  border-radius: 19px;
  background: linear-gradient(135deg, #1677ff, #4e9bff);
  color: #fff;
  font-size: 14px;
  cursor: pointer;
}
.submit:disabled { background: #c0c6d4; cursor: not-allowed; }
.submit:hover:not(:disabled) { filter: brightness(1.06); }
.empty { text-align: center; margin-top: 100px; color: #333; font-size: 15px; }
.empty .muted { color: #9aa3b5; font-size: 13px; margin-top: 8px; }
.go-shop {
  margin-top: 18px;
  height: 36px;
  padding: 0 26px;
  border: none;
  border-radius: 18px;
  background: linear-gradient(135deg, #1677ff, #4e9bff);
  color: #fff;
  font-size: 13px;
  cursor: pointer;
}
</style>
