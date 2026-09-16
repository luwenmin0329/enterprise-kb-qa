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

      <!-- 备注 -->
      <div class="card">
        <div class="card-title">订单备注</div>
        <el-input v-model="remark" type="textarea" :rows="2" maxlength="100" show-word-limit
                  placeholder="选填：给商家留言（如配送时间要求）" />
      </div>

      <!-- 提交栏 -->
      <div class="submit-bar">
        <span class="summary">共 {{ payableItems.length }} 种 / {{ totalQty }} 件，合计
          <b class="amount">¥{{ totalAmount.toLocaleString() }}</b></span>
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
import { createOrder, fetchAddresses, payOrder } from '../api/shop'

const router = useRouter()
const addresses = ref([])
const selectedId = ref(null)
const remark = ref('')
const submitting = ref(false)

// 可结算商品 = 购物车中 id 以 P 开头（B 商品）的条目
// 注意：cartItems 是 reactive 数组（data/shop.js 导出），直接 .filter，无 .value
const payableItems = computed(() => cartItems.filter((it) => /^P\d+$/.test(it.id)))
const blockedCount = computed(() => cartItems.length - payableItems.value.length)
const totalQty = computed(() => payableItems.value.reduce((s, it) => s + it.qty, 0))
const totalAmount = computed(() => payableItems.value.reduce((s, it) => s + it.price * it.qty, 0))

onMounted(async () => {
  try {
    const data = await fetchAddresses()
    addresses.value = data.items || []
    const def = addresses.value.find((a) => a.is_default)
    selectedId.value = def ? def.address_id : (addresses.value[0]?.address_id || null)
  } catch (e) { /* 拦截器已提示 */ }
})

async function submit() {
  if (!selectedId.value) {
    ElMessage.warning('请先选择收货地址')
    return
  }
  submitting.value = true
  try {
    // 1) 创建订单（价格以后端 B 商品数据为准）
    const order = await createOrder({
      address_id: selectedId.value,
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
