<template>
  <div class="mall-page">
    <!-- ===== 顶部导航 ===== -->
    <header class="top-bar">
      <router-link to="/" class="logo">
        <span class="logo-icon"></span>
        <span class="logo-name">网上购物商城</span>
      </router-link>
      <div class="search-box">
        <input
          v-model="searchText"
          class="search-input"
          type="text"
          placeholder="请输入商品名称"
          @keydown.enter="onSearch"
        />
        <button class="search-btn" @click="onSearch">搜索</button>
      </div>
      <nav class="top-nav">
        <router-link to="/" class="nav-item" exact-active-class="active">首页</router-link>
        <router-link to="/cart" class="nav-item" active-class="active">
          购物车<el-badge v-if="cartCount > 0" :value="cartCount" class="cart-badge" />
        </router-link>
        <router-link to="/coupon" class="nav-item" active-class="active">优惠券</router-link>
        <router-link to="/message" class="nav-item" active-class="active">消息</router-link>
      </nav>
      <!-- 登录态：未登录显示 游客+登录入口；已登录显示 用户名+退出 -->
      <div v-if="loggedIn" class="user-entry">
        <span class="user-name">Hi，{{ username }}</span>
        <span class="user-action" @click="onLogout">退出</span>
      </div>
      <div v-else class="user-entry">
        <span class="user-name">Hi，游客</span>
        <router-link to="/login" class="user-action">登录/注册</router-link>
      </div>
    </header>

    <!-- ===== 主体 ===== -->
    <div class="mall-body">
      <!-- 左侧：主题市场分类 -->
      <aside class="catalog">
        <div class="catalog-title">主题市场</div>
        <ul class="catalog-list">
          <li v-for="c in categories" :key="c" class="catalog-item" @click="goCategory(c)">{{ c }}</li>
        </ul>
      </aside>

      <!-- 中间：主图 / 热门标签 / 热卖商品 -->
      <main class="content">
        <section class="hero">
          <div class="hero-text">
            <h1 class="hero-title">AI 智能客服，7×24 小时在线</h1>
            <p class="hero-sub">可以咨询售前、物流、退换货、价保等问题</p>
            <button class="hero-ask-btn" @click="chatVisible = true">问AI</button>
          </div>
          <div class="hero-art" aria-hidden="true">
            <svg viewBox="0 0 200 140" width="200" height="140">
              <rect x="20" y="30" width="160" height="96" rx="18" fill="#ffffff" stroke="#bcd6ff" stroke-width="2" />
              <rect x="44" y="20" width="22" height="22" rx="6" fill="#8cb8ff" />
              <rect x="134" y="20" width="22" height="22" rx="6" fill="#8cb8ff" />
              <circle cx="78" cy="66" r="10" fill="#1677ff" />
              <circle cx="122" cy="66" r="10" fill="#1677ff" />
              <rect x="70" y="88" width="60" height="8" rx="4" fill="#c9dcff" />
              <rect x="82" y="104" width="36" height="8" rx="4" fill="#e2ecff" />
            </svg>
          </div>
        </section>

        <section class="hot-tags">
          <span class="section-label">热门标签</span>
          <span v-for="t in hotTags" :key="t" class="tag" @click="goTag(t)">{{ t }}</span>
        </section>

        <section class="hot-products">
          <div class="section-label">热卖商品</div>
          <div class="product-grid">
            <div v-for="(p, i) in hotProducts" :key="p.id" class="product-card" @click="goProduct(p)">
              <div class="product-thumb" :style="{ background: p.bg }">
                <!-- 【修复】有主图则渲染真实图片；无图或加载失败时降级为序号占位 -->
                <img v-if="p.image_url" :src="p.image_url" class="thumb-img" alt="" @error="p.image_url = ''" />
                <template v-else>{{ i + 1 }}</template>
              </div>
              <div class="product-no">热销{{ i + 1 }}号</div>
              <div class="product-name">{{ p.name }}</div>
            </div>
          </div>
        </section>
      </main>

      <!-- 右侧：游客/用户信息面板 -->
      <aside class="user-panel">
        <div v-if="loggedIn" class="panel-user">Hi，{{ username }}</div>
        <div v-else class="panel-user">Hi，游客</div>
        <div class="panel-grid">
          <div class="panel-item" @click="$router.push('/cart')"><el-icon><ShoppingCart /></el-icon><span>购物车</span></div>
          <div class="panel-item" @click="placeholder"><el-icon><Location /></el-icon><span>我的地址</span></div>
          <div class="panel-item" @click="placeholder"><el-icon><List /></el-icon><span>我的订单</span></div>
          <div class="panel-item" @click="placeholder"><el-icon><Setting /></el-icon><span>个人设置</span></div>
        </div>
        <div class="panel-notice">公告：近期物流高峰期，请您耐心等待</div>
      </aside>
    </div>

    <!-- 右下角 AI 客服悬浮球 + 对话窗 -->
    <ChatBall v-model:visible="chatVisible" />
    <ChatWindow v-model:visible="chatVisible" />
  </div>
</template>

<script setup>
// 商城首页（消费者端主页面）：参照「网上购物商城」风格设计稿实现
// 顶部导航/搜索/分类/标签/右侧面板均已接通：搜索页 / 购物车 / 优惠券 / 消息
// 首页数据源：后端 /api/shop/home（B 的 data/raw 真实商品）；后端不可用时降级本地演示数据
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ShoppingCart, Location, List, Setting } from '@element-plus/icons-vue'
import ChatBall from '../components/ChatBall.vue'
import ChatWindow from '../components/ChatWindow.vue'
import { fetchHome } from '../api/shop'
import { cartCount, categories as localCategories, hotTags as localHotTags, products as localProducts } from '../data/shop'
import { clearLogin, getLoginUsername, isLoggedIn } from '../api/auth'

const router = useRouter()
const searchText = ref('')
const chatVisible = ref(false)

// 登录态（游客可浏览；登录入口在顶部导航，详见 /login）
const loggedIn = ref(isLoggedIn())
const username = ref(getLoginUsername())

/** 退出登录：清本地登录态并刷新当前展示 */
function onLogout() {
  clearLogin()
  loggedIn.value = false
  username.value = ''
}

// 首页板块（后端数据；降级时用本地演示数据）
const categories = ref([])
const hotTags = ref([])
const hotProducts = ref([])

// 商品缩略图底色（后端数据不含前端样式字段，按序号取色）
const THUMB_BG = [
  'linear-gradient(135deg,#e8f2ff,#cfe3ff)',
  'linear-gradient(135deg,#e6f7f0,#c6ecdd)',
  'linear-gradient(135deg,#f0f0f4,#d9dbe3)',
  'linear-gradient(135deg,#fff3e2,#ffe0bd)'
]

function applyHome(h) {
  categories.value = h.categories || []
  hotTags.value = h.hot_tags || []
  hotProducts.value = (h.hot_goods || []).map((p, i) => ({ ...p, bg: THUMB_BG[i % THUMB_BG.length] }))
}

onMounted(async () => {
  try {
    const h = await fetchHome()
    applyHome(h)
  } catch (e) {
    // 后端不可用 → 降级本地演示数据（联调提示）
    console.warn('首页接口不可用，降级本地演示数据:', e?.message || e)
    categories.value = [...localCategories]
    hotTags.value = [...localHotTags]
    hotProducts.value = localProducts.slice(0, 4).map((p, i) => ({ ...p, sales_text: `热销${i + 1}号` }))
  }
})

function onSearch() {
  const kw = searchText.value.trim()
  router.push({ path: '/search', query: kw ? { kw } : {} })
}

function goCategory(c) {
  router.push({ path: '/search', query: { kw: c } })
}

function goTag(t) {
  router.push({ path: '/search', query: { kw: t } })
}

function goProduct(p) {
  router.push({ path: '/search', query: { kw: p.name } })
}

function placeholder() {
  ElMessage.info('演示占位：该功能开发中，敬请期待')
}
</script>

<style scoped>
.mall-page {
  min-height: 100vh;
  background: #f5f6fa;
  padding-bottom: 40px;
}

/* ---- 顶部导航 ---- */
.top-bar {
  display: flex;
  align-items: center;
  gap: 24px;
  height: 56px;
  padding: 0 24px;
  background: #fff;
  border-bottom: 1px solid #eef0f5;
  position: sticky;
  top: 0;
  z-index: 20;
}
.logo { display: flex; align-items: center; gap: 8px; flex-shrink: 0; }
.logo-icon {
  width: 26px; height: 26px; border-radius: 8px;
  background: linear-gradient(135deg, #1677ff, #4e9bff);
  position: relative;
}
.logo-icon::after {
  content: '';
  position: absolute; left: 7px; top: 7px;
  width: 12px; height: 12px; border-radius: 50%;
  border: 2px solid #fff;
}
.logo-name { font-size: 18px; font-weight: 700; color: #1f2d3d; }
.search-box { flex: 1; display: flex; max-width: 420px; }
.search-input {
  flex: 1;
  height: 34px;
  padding: 0 12px;
  border: 1px solid #d9e2ef;
  border-right: none;
  border-radius: 6px 0 0 6px;
  outline: none;
  font-size: 13px;
  background: #f7f9fc;
}
.search-input:focus { background: #fff; border-color: #1677ff; }
.search-btn {
  height: 34px;
  padding: 0 18px;
  border: none;
  border-radius: 0 6px 6px 0;
  background: #1677ff;
  color: #fff;
  font-size: 13px;
  cursor: pointer;
}
.search-btn:hover { background: #3d8cff; }
.top-nav { display: flex; gap: 22px; margin-left: auto; align-items: center; }
.nav-item { font-size: 14px; color: #4b5565; cursor: pointer; padding: 4px 0; position: relative; }
.nav-item:hover { color: #1677ff; }
.nav-item.active { color: #1677ff; font-weight: 600; border-bottom: 2px solid #1677ff; }
.cart-badge { margin-left: 4px; }
.user-entry { font-size: 14px; color: #4b5565; flex-shrink: 0; display: flex; align-items: center; gap: 8px; }
.user-name { max-width: 120px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.user-action {
  font-size: 13px;
  color: #1677ff;
  cursor: pointer;
  padding: 3px 10px;
  border-radius: 12px;
  background: #eaf2ff;
  white-space: nowrap;
}
.user-action:hover { background: #d3e7ff; }

/* ---- 主体三栏 ---- */
.mall-body {
  display: flex;
  gap: 16px;
  padding: 16px 24px;
  max-width: 1280px;
  margin: 0 auto;
  align-items: flex-start;
}

/* 左侧分类栏 */
.catalog {
  width: 180px;
  flex-shrink: 0;
  background: #fff;
  border-radius: 10px;
  padding: 14px 0;
  border: 1px solid #eef0f5;
}
.catalog-title {
  font-size: 15px;
  font-weight: 700;
  color: #1f2d3d;
  padding: 0 18px 10px;
  border-bottom: 1px solid #f2f4f8;
}
.catalog-list { list-style: none; padding: 6px 0; }
.catalog-item {
  padding: 9px 18px;
  font-size: 13px;
  color: #4b5565;
  cursor: pointer;
}
.catalog-item:hover { color: #1677ff; background: #f0f6ff; }

/* 中间内容 */
.content { flex: 1; min-width: 0; }
.hero {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: linear-gradient(135deg, #eaf2ff, #ffffff 60%, #f4f9ff);
  border: 1px solid #e3edff;
  border-radius: 10px;
  padding: 28px 32px;
  min-height: 140px;
}
.hero-title { font-size: 22px; color: #1f2d3d; margin-bottom: 8px; }
.hero-sub { font-size: 14px; color: #7a8699; margin-bottom: 16px; }
.hero-ask-btn {
  height: 36px;
  padding: 0 22px;
  border: none;
  border-radius: 18px;
  background: linear-gradient(135deg, #1677ff, #4e9bff);
  color: #fff;
  font-size: 14px;
  cursor: pointer;
  box-shadow: 0 4px 12px rgba(22, 119, 255, 0.28);
}
.hero-ask-btn:hover { filter: brightness(1.06); }
.hero-art { flex-shrink: 0; }

/* 热门标签 */
.hot-tags {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  margin: 16px 0;
  background: #fff;
  border-radius: 10px;
  padding: 12px 16px;
  border: 1px solid #eef0f5;
}
.section-label { font-size: 14px; font-weight: 700; color: #1f2d3d; }
.tag {
  font-size: 12px;
  color: #4b5565;
  background: #f5f7fa;
  border-radius: 12px;
  padding: 3px 12px;
  cursor: pointer;
}
.tag:hover { color: #1677ff; background: #eaf2ff; }

/* 热卖商品 */
.hot-products {
  background: #fff;
  border-radius: 10px;
  padding: 14px 16px;
  border: 1px solid #eef0f5;
}
.product-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: 14px;
  margin-top: 12px;
}
.product-card {
  border: 1px solid #f0f2f7;
  border-radius: 10px;
  padding: 12px;
  cursor: pointer;
  transition: box-shadow 0.2s;
}
.product-card:hover { box-shadow: 0 6px 16px rgba(31, 45, 61, 0.08); }
.product-thumb {
  height: 92px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 26px;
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
.product-no { font-size: 12px; color: #1677ff; margin-top: 10px; }
.product-name {
  font-size: 13px;
  color: #2b3648;
  margin-top: 4px;
  line-height: 1.5;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

/* 右侧用户面板 */
.user-panel {
  width: 220px;
  flex-shrink: 0;
  background: #fff;
  border-radius: 10px;
  padding: 16px;
  border: 1px solid #eef0f5;
}
.panel-user { font-size: 15px; font-weight: 700; color: #1f2d3d; margin-bottom: 12px; }
.panel-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
  margin-bottom: 14px;
}
.panel-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: #4b5565;
  background: #f7f9fc;
  border-radius: 8px;
  padding: 12px 0;
  cursor: pointer;
}
.panel-item .el-icon { font-size: 18px; color: #1677ff; }
.panel-item:hover { background: #eaf2ff; }
.panel-notice {
  font-size: 12px;
  color: #ad6800;
  background: #fff7e6;
  border: 1px solid #ffd591;
  border-radius: 8px;
  padding: 8px 10px;
  line-height: 1.5;
}
</style>
