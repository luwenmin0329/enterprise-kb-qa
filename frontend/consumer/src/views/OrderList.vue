<template>
  <div class="order-page">
    <SubPageHeader title="我的订单" />

    <!-- 状态筛选 -->
    <div class="tabs">
      <span v-for="t in TABS" :key="t.value" class="tab" :class="{ on: status === t.value }"
            @click="switchTab(t.value)">{{ t.label }}</span>
    </div>

    <!-- 订单列表 -->
    <div v-if="orders.length" class="order-list">
      <div v-for="o in orders" :key="o.order_id" class="order-card" @click="goDetail(o.order_id)">
        <div class="order-head">
          <span class="oid">订单号 {{ o.order_id }}</span>
          <span class="status" :class="o.status">{{ o.status_text }}</span>
        </div>
        <div class="order-goods">
          <div v-for="(g, i) in o.items" :key="i" class="goods-row">
            <div class="thumb" :style="{ background: '#eef2f8' }">
              <img v-if="g.image_url" :src="g.image_url" class="thumb-img" alt="" @error="g.image_url = ''" />
              <template v-else>{{ g.name.slice(0, 1) }}</template>
            </div>
            <div class="goods-info">
              <div class="gname">{{ g.name }}</div>
              <div class="gmeta">{{ g.spec || '默认规格' }} × {{ g.qty }}</div>
            </div>
            <div class="gprice">¥{{ g.price.toLocaleString() }}</div>
          </div>
        </div>
        <div class="order-foot">
          <span class="count">共 {{ o.item_count }} 件，合计 <b class="amount">¥{{ o.total_amount.toLocaleString() }}</b></span>
          <span class="time">{{ o.created_at }}</span>
        </div>
        <div class="order-ops" @click.stop>
          <template v-if="o.status === 'pending'">
            <button class="btn ghost" @click="cancel(o)">取消订单</button>
            <button class="btn primary" @click="pay(o)">去支付</button>
          </template>
          <span v-else class="op-hint">{{ o.status === 'paid' ? '等待商家发货' : '订单已取消' }}</span>
        </div>
      </div>
    </div>

    <!-- 空状态 -->
    <div v-else class="empty">
      <p>暂无相关订单</p>
      <p class="muted">去商城逛逛，把心仪的商品加入购物车吧</p>
      <button class="go-shop" @click="$router.push('/')">去逛逛</button>
    </div>
  </div>
</template>

<script setup>
// 我的订单页（C 侧 Demo，2026-09-15）：状态筛选 + 订单卡片 + 去支付 / 取消
// 对接 GET /api/shop/order/list、POST pay/cancel；模拟支付 pending→paid
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import SubPageHeader from '../components/SubPageHeader.vue'
import { cancelOrder, fetchOrders, payOrder } from '../api/shop'

const TABS = [
  { label: '全部', value: '' },
  { label: '待支付', value: 'pending' },
  { label: '已支付', value: 'paid' },
  { label: '已取消', value: 'cancelled' }
]

const router = useRouter()
const status = ref('')
const orders = ref([])

onMounted(load)

async function load() {
  try {
    const data = await fetchOrders({ page: 1, page_size: 50 })
    let items = data.items || []
    if (status.value) items = items.filter((o) => o.status === status.value)
    orders.value = items
  } catch (e) { /* 拦截器已提示 */ }
}

function switchTab(v) {
  status.value = v
  load()
}

function goDetail(orderId) {
  router.push(`/order/${orderId}`)
}

async function pay(o) {
  try {
    await ElMessageBox.confirm(`确认支付订单 ${o.order_id} 的 ¥${o.total_amount.toLocaleString()}？`, '模拟支付', { type: 'info' })
    const r = await payOrder(o.order_id)
    ElMessage.success(`支付成功：${r.status_text}`)
    await load()
  } catch (e) {
    // 用户取消或接口失败：忽略（拦截器已提示）
  }
}

async function cancel(o) {
  try {
    await ElMessageBox.confirm(`确认取消订单 ${o.order_id}？`, '取消订单', { type: 'warning' })
    const r = await cancelOrder(o.order_id)
    ElMessage.success(`订单已取消：${r.status_text}`)
    await load()
  } catch (e) {
    // 用户取消或接口失败：忽略
  }
}
</script>

<style scoped>
.order-page { min-height: 100vh; background: #f5f6fa; padding-bottom: 40px; }
.tabs {
  display: flex;
  gap: 6px;
  max-width: 640px;
  margin: 12px auto 0;
  padding: 0 16px;
}
.tab {
  padding: 6px 16px;
  border-radius: 16px;
  background: #fff;
  color: #4b5565;
  font-size: 13px;
  cursor: pointer;
  border: 1px solid #eef0f5;
}
.tab.on { background: #eaf2ff; color: #1677ff; font-weight: 600; border-color: #1677ff; }
.order-list { max-width: 640px; margin: 12px auto 0; padding: 0 16px; }
.order-card {
  background: #fff;
  border-radius: 12px;
  border: 1px solid #eef0f5;
  padding: 14px 16px;
  margin-bottom: 12px;
  cursor: pointer;
}
.order-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }
.oid { font-size: 12px; color: #9aa3b5; }
.status { font-size: 13px; font-weight: 600; }
.status.pending { color: #ff8a3d; }
.status.paid { color: #1c9d55; }
.status.cancelled { color: #9aa3b5; }
.order-goods { border-top: 1px dashed #eef0f5; padding-top: 8px; }
.goods-row { display: flex; align-items: center; gap: 12px; padding: 6px 0; }
.thumb {
  width: 48px;
  height: 48px;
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
.gname { font-size: 13px; color: #2b3648; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.gmeta { font-size: 12px; color: #9aa3b5; margin-top: 3px; }
.gprice { font-size: 13px; color: #4b5565; }
.order-foot {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-top: 8px;
  border-top: 1px dashed #eef0f5;
  padding-top: 8px;
}
.count { font-size: 12px; color: #7a8699; }
.amount { font-size: 16px; color: #e5484d; }
.time { font-size: 12px; color: #c0c6d4; }
.order-ops { display: flex; justify-content: flex-end; gap: 10px; margin-top: 10px; }
.btn { height: 32px; padding: 0 18px; border-radius: 16px; font-size: 13px; cursor: pointer; border: none; }
.btn.ghost { background: #f5f7fa; color: #4b5565; }
.btn.ghost:hover { background: #eef1f6; }
.btn.primary { background: linear-gradient(135deg, #1677ff, #4e9bff); color: #fff; }
.btn.primary:hover { filter: brightness(1.06); }
.op-hint { font-size: 13px; color: #9aa3b5; }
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
