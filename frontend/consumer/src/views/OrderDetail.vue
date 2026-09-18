<template>
  <div class="detail-page">
    <SubPageHeader title="订单详情" />

    <div v-if="order" class="detail-body">
      <!-- 状态条 -->
      <div class="status-bar" :class="order.status">
        <div class="status-text">{{ order.status_text }}</div>
        <div class="status-time">
          <template v-if="order.status === 'paid'">支付时间：{{ order.paid_at }}</template>
          <template v-else-if="order.status === 'cancelled'">取消时间：{{ order.cancelled_at }}</template>
          <template v-else>下单时间：{{ order.created_at }}</template>
        </div>
      </div>

      <!-- 收货信息 -->
      <div class="card">
        <div class="card-title">收货信息</div>
        <div class="receiver-row">
          <span class="name">{{ order.receiver }}</span>
          <span class="phone">{{ order.phone }}</span>
        </div>
        <div class="addr">{{ order.address_text }}</div>
        <div v-if="order.remark" class="remark">备注：{{ order.remark }}</div>
      </div>

      <!-- 商品明细 -->
      <div class="card">
        <div class="card-title">商品清单</div>
        <div v-for="(g, i) in order.items" :key="i" class="goods-row">
          <div class="thumb" :style="{ background: '#eef2f8' }">
            <img v-if="g.image_url" :src="g.image_url" class="thumb-img" alt="" @error="g.image_url = ''" />
            <template v-else>{{ g.name.slice(0, 1) }}</template>
          </div>
          <div class="goods-info">
            <div class="gname">{{ g.name }}</div>
            <div class="gmeta">{{ g.spec || '默认规格' }} × {{ g.qty }}</div>
          </div>
          <div class="gprice">
            <div>¥{{ (g.price * g.qty).toLocaleString() }}</div>
            <div class="unit">¥{{ g.price.toLocaleString() }}/件</div>
          </div>
        </div>
        <div class="total-row">
          共 {{ order.item_count }} 件，合计 <b class="amount">¥{{ order.total_amount.toLocaleString() }}</b>
        </div>
      </div>

      <!-- 订单信息 -->
      <div class="card">
        <div class="card-title">订单信息</div>
        <div class="meta-row"><span>订单编号</span><span>{{ order.order_id }}</span></div>
        <div class="meta-row"><span>下单时间</span><span>{{ order.created_at }}</span></div>
        <div class="meta-row"><span>订单状态</span><span>{{ order.status_text }}</span></div>
      </div>

      <!-- 操作按钮 -->
      <div v-if="order.status === 'pending'" class="ops">
        <button class="btn ghost" @click="cancel">取消订单</button>
        <button class="btn primary" @click="pay">模拟支付 ¥{{ order.total_amount.toLocaleString() }}</button>
      </div>
      <div v-else class="ops">
        <button class="btn ghost" @click="$router.push('/orders')">返回订单列表</button>
      </div>
    </div>

    <div v-else class="empty">
      <p>订单不存在或已删除</p>
      <button class="go-back" @click="$router.push('/orders')">返回订单列表</button>
    </div>
  </div>
</template>

<script setup>
// 订单详情页（C 侧 Demo，2026-09-15）：状态 + 收货信息 + 商品清单 + 模拟支付 / 取消
// 对接 GET /api/shop/order/{id}、POST pay/cancel
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import SubPageHeader from '../components/SubPageHeader.vue'
import { cancelOrder, fetchOrderDetail, payOrder } from '../api/shop'

const route = useRoute()
const router = useRouter()
const order = ref(null)

onMounted(load)

async function load() {
  try {
    order.value = await fetchOrderDetail(route.params.id)
  } catch (e) { /* 拦截器已提示 */ }
}

async function pay() {
  try {
    await ElMessageBox.confirm(`确认支付 ¥${order.value.total_amount.toLocaleString()}？`, '模拟支付', { type: 'info' })
    const r = await payOrder(order.value.order_id)
    ElMessage.success(`支付成功：${r.status_text}`)
    await load()
  } catch (e) { /* 取消或失败：忽略 */ }
}

async function cancel() {
  try {
    await ElMessageBox.confirm('确认取消该订单？', '取消订单', { type: 'warning' })
    const r = await cancelOrder(order.value.order_id)
    ElMessage.success(`订单已取消：${r.status_text}`)
    await load()
  } catch (e) { /* 取消或失败：忽略 */ }
}
</script>

<style scoped>
.detail-page { min-height: 100vh; background: #f5f6fa; padding-bottom: 40px; }
.detail-body { max-width: 640px; margin: 16px auto 0; padding: 0 16px; }
.status-bar {
  border-radius: 12px;
  padding: 20px;
  color: #fff;
  margin-bottom: 12px;
}
.status-bar.pending { background: linear-gradient(135deg, #ff8a3d, #ffb35d); }
.status-bar.paid { background: linear-gradient(135deg, #1c9d55, #35b96f); }
.status-bar.cancelled { background: linear-gradient(135deg, #9aa3b5, #b6bdc9); }
.status-text { font-size: 20px; font-weight: 700; }
.status-time { font-size: 13px; opacity: 0.9; margin-top: 6px; }
.card {
  background: #fff;
  border-radius: 12px;
  border: 1px solid #eef0f5;
  padding: 16px;
  margin-bottom: 12px;
}
.card-title { font-size: 14px; font-weight: 700; color: #1f2d3d; margin-bottom: 12px; }
.receiver-row { display: flex; gap: 12px; align-items: baseline; }
.name { font-size: 15px; font-weight: 700; color: #1f2d3d; }
.phone { font-size: 13px; color: #7a8699; }
.addr { font-size: 13px; color: #4b5565; margin-top: 6px; line-height: 1.5; }
.remark { font-size: 12px; color: #ad6800; background: #fff7e6; border-radius: 6px; padding: 6px 10px; margin-top: 10px; }
.goods-row { display: flex; align-items: center; gap: 12px; padding: 8px 0; border-top: 1px dashed #f2f4f8; }
.goods-row:first-of-type { border-top: none; }
.thumb {
  width: 56px;
  height: 56px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 20px;
  font-weight: 700;
  color: #fff;
  overflow: hidden;
  flex-shrink: 0;
}
.thumb-img { width: 100%; height: 100%; object-fit: cover; }
.goods-info { flex: 1; min-width: 0; }
.gname { font-size: 13px; color: #2b3648; }
.gmeta { font-size: 12px; color: #9aa3b5; margin-top: 4px; }
.gprice { text-align: right; font-size: 14px; color: #2b3648; }
.unit { font-size: 11px; color: #c0c6d4; margin-top: 2px; }
.total-row {
  text-align: right;
  font-size: 13px;
  color: #4b5565;
  border-top: 1px dashed #eef0f5;
  padding-top: 10px;
  margin-top: 6px;
}
.amount { font-size: 18px; color: #e5484d; }
.meta-row {
  display: flex;
  justify-content: space-between;
  font-size: 13px;
  color: #7a8699;
  padding: 5px 0;
}
.meta-row span:last-child { color: #2b3648; }
.ops { display: flex; gap: 12px; justify-content: flex-end; }
.btn { height: 38px; padding: 0 26px; border-radius: 19px; font-size: 14px; cursor: pointer; border: none; }
.btn.ghost { background: #f5f7fa; color: #4b5565; }
.btn.ghost:hover { background: #eef1f6; }
.btn.primary { background: linear-gradient(135deg, #1677ff, #4e9bff); color: #fff; }
.btn.primary:hover { filter: brightness(1.06); }
.empty { text-align: center; margin-top: 100px; color: #333; font-size: 15px; }
.go-back {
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
