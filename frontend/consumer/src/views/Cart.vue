<template>
  <div class="cart-page">
    <SubPageHeader title="购物车">
      <template #right>
        <span class="clear-all" @click="doClear">清空</span>
      </template>
    </SubPageHeader>

    <!-- 购物车列表 -->
    <div v-if="cartItems.length" class="cart-body">
      <div v-for="item in cartItems" :key="item.id" class="cart-item">
        <!-- 【修复】有主图则渲染真实图片；无图或加载失败时降级为首字占位 -->
        <div class="thumb" :style="{ background: productOf(item).bg }">
          <img v-if="productOf(item).image_url" :src="productOf(item).image_url" class="thumb-img" alt="" @error="productOf(item).image_url = ''" />
          <template v-else>{{ productOf(item).name.slice(0, 1) }}</template>
        </div>
        <div class="info">
          <div class="name">{{ productOf(item).name }}</div>
          <div class="category">{{ productOf(item).category }}</div>
          <div class="foot">
            <span class="price">¥{{ productOf(item).price.toLocaleString() }}</span>
            <div class="qty">
              <button class="qty-btn" @click="setQty(item.id, item.qty - 1)">−</button>
              <span class="qty-num">{{ item.qty }}</span>
              <button class="qty-btn" @click="setQty(item.id, item.qty + 1)">+</button>
            </div>
          </div>
        </div>
      </div>

      <!-- 结算栏 -->
      <div class="cart-footer">
        <span class="summary">共 {{ cartCount }} 件，合计 <b class="total">¥{{ cartTotal.toLocaleString() }}</b></span>
        <button class="checkout" @click="checkout">结算</button>
      </div>
    </div>

    <!-- 空购物车 -->
    <div v-else class="empty">
      <p>购物车空空如也～</p>
      <p class="muted">去商城挑点好东西吧</p>
      <button class="go-shop" @click="$router.push('/')">去逛逛</button>
    </div>
  </div>
</template>

<script setup>
// 购物车页（Demo：localStorage 持久化；条目优先读快照，兼容后端 /api/shop 商品）
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import SubPageHeader from '../components/SubPageHeader.vue'
import { cartCount, cartItems, cartTotal, productsById, setQty, clearCart } from '../data/shop'

const $router = useRouter()

function productOf(item) {
  if (item.name) return item // 快照商品（含后端商品）
  return productsById[item.id] || { name: '未知商品', price: 0, category: '-', bg: '#eee' }
}

function doClear() {
  clearCart() // 2026-09-18 修复：持久化清空，刷新后不再恢复默认演示商品
  ElMessage.success('购物车已清空')
}

function checkout() {
  // 结算链路（C 侧 Demo，2026-09-15）：跳确认订单页 → 选地址 → 创建订单 → 模拟支付
  $router.push('/checkout')
}
</script>

<style scoped>
.cart-page { min-height: 100vh; background: #f5f6fa; padding-bottom: 100px; }
.clear-all { font-size: 13px; color: #8a93a6; cursor: pointer; }
.clear-all:hover { color: #e5484d; }
.cart-body { max-width: 720px; margin: 16px auto 0; padding: 0 16px; }
.cart-item {
  display: flex;
  gap: 14px;
  background: #fff;
  border-radius: 10px;
  padding: 14px;
  margin-bottom: 12px;
  border: 1px solid #eef0f5;
}
.thumb {
  width: 84px;
  height: 84px;
  border-radius: 8px;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 28px;
  font-weight: 700;
  color: #fff;
  text-shadow: 0 1px 4px rgba(0, 0, 0, 0.12);
  overflow: hidden;
}
/* 【修复】商品主图撑满缩略图区域 */
.thumb-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  border-radius: 8px;
  display: block;
}
.info { flex: 1; min-width: 0; display: flex; flex-direction: column; }
.name { font-size: 14px; color: #2b3648; line-height: 1.5; }
.category { font-size: 12px; color: #9aa3b5; margin-top: 4px; }
.foot {
  margin-top: auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-top: 8px;
}
.price { font-size: 16px; font-weight: 700; color: #e5484d; }
.qty { display: flex; align-items: center; gap: 8px; }
.qty-btn {
  width: 26px;
  height: 26px;
  border-radius: 50%;
  border: 1px solid #d9e2ef;
  background: #fff;
  color: #4b5565;
  font-size: 14px;
  cursor: pointer;
  line-height: 1;
}
.qty-btn:hover { border-color: #1677ff; color: #1677ff; }
.qty-num { min-width: 20px; text-align: center; font-size: 14px; }
.cart-footer {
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
  max-width: 720px;
  margin: 0 auto;
}
.summary { font-size: 13px; color: #4b5565; }
.total { font-size: 20px; color: #e5484d; }
.checkout {
  height: 38px;
  padding: 0 32px;
  border: none;
  border-radius: 19px;
  background: linear-gradient(135deg, #1677ff, #4e9bff);
  color: #fff;
  font-size: 14px;
  cursor: pointer;
}
.checkout:hover { filter: brightness(1.06); }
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
