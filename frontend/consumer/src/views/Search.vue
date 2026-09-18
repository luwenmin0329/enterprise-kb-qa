<template>
  <div class="search-page">
    <SubPageHeader title="搜索结果" />

    <!-- 搜索栏 -->
    <div class="search-bar">
      <input
        v-model="kw"
        class="search-input"
        type="text"
        placeholder="请输入商品名称"
        @keydown.enter="doSearch"
      />
      <button class="search-btn" @click="doSearch">搜索</button>
    </div>

    <!-- 热门标签快捷筛选 -->
    <div class="hot-tags">
      <span class="label">热门：</span>
      <span
        v-for="t in hotTags"
        :key="t"
        class="tag"
        :class="{ on: kw === t }"
        @click="kw = t; doSearch()"
      >{{ t }}</span>
    </div>

    <div class="result-meta">共 {{ total }} 件商品</div>

    <!-- 结果列表 -->
    <div v-if="results.length" class="product-grid">
      <div v-for="p in results" :key="p.id" class="product-card">
        <!-- 【修复】有主图则渲染真实图片；无图或加载失败时降级为首字占位 -->
        <div class="product-thumb" :style="{ background: p.bg }">
          <img v-if="p.image_url" :src="p.image_url" class="thumb-img" alt="" @error="p.image_url = ''" />
          <template v-else>{{ p.name.slice(0, 1) }}</template>
        </div>
        <div class="product-info">
          <div class="product-name">{{ p.name }}</div>
          <div class="product-code">商品编号：{{ p.id }}</div>
          <div class="product-meta">
            <el-tag size="small" type="info">{{ p.category }}</el-tag>
            <el-tag v-if="p.tag" size="small" type="danger">{{ p.tag }}</el-tag>
          </div>
          <div class="product-foot">
            <span class="price">¥{{ p.price.toLocaleString() }}</span>
            <button class="add-btn" @click="onAdd(p)">加入购物车</button>
          </div>
        </div>
      </div>
    </div>

    <!-- 空结果 -->
    <div v-else class="empty">
      <p>没有找到与「{{ kw }}」相关的商品</p>
      <p class="muted">换个关键词试试，或点击上方热门标签</p>
    </div>
  </div>
</template>

<script setup>
// 搜索结果页：对接后端 /api/shop/goods/search（B 的 data/raw 真实商品）
// 关键词匹配名称/分类/规格/参数；后端不可用时降级本地演示数据
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import SubPageHeader from '../components/SubPageHeader.vue'
import { searchGoods } from '../api/shop'
import { addToCart, hotTags, products as localProducts } from '../data/shop'

const route = useRoute()
const router = useRouter()

const kw = ref((route.query.kw || '').toString())
const results = ref([])
const total = ref(0)

// 商品缩略图底色（后端数据不含前端样式字段，按序号取色）
const THUMB_BG = [
  'linear-gradient(135deg,#e8f2ff,#cfe3ff)',
  'linear-gradient(135deg,#e6f7f0,#c6ecdd)',
  'linear-gradient(135deg,#f0f0f4,#d9dbe3)',
  'linear-gradient(135deg,#fff3e2,#ffe0bd)'
]

function applyLocal() {
  const q = kw.value.trim().toLowerCase()
  const list = q
    ? localProducts.filter((p) => p.name.toLowerCase().includes(q) || p.category.includes(q) || p.tag.includes(q))
    : localProducts
  results.value = list
  total.value = list.length
}

async function doSearch() {
  router.replace({ path: '/search', query: { kw: kw.value.trim() } })
  const q = kw.value.trim()
  try {
    const data = await searchGoods({ keyword: q, page: 1, page_size: 100 })
    results.value = (data.items || []).map((p, i) => ({ ...p, bg: THUMB_BG[i % THUMB_BG.length] }))
    total.value = data.total || 0
  } catch (e) {
    // 后端不可用 → 降级本地演示数据（联调提示）
    console.warn('搜索接口不可用，降级本地演示数据:', e?.message || e)
    applyLocal()
  }
}

onMounted(doSearch)

function onAdd(p) {
  addToCart(p)
  ElMessage.success(`已加入购物车：${p.name}`)
}
</script>

<style scoped>
.search-page { min-height: 100vh; background: #f5f6fa; padding-bottom: 32px; }
.search-bar {
  display: flex;
  gap: 10px;
  padding: 14px 20px;
  max-width: 960px;
  margin: 0 auto;
}
.search-input {
  flex: 1;
  height: 36px;
  padding: 0 14px;
  border: 1px solid #d9e2ef;
  border-radius: 18px;
  outline: none;
  font-size: 13px;
  background: #fff;
}
.search-input:focus { border-color: #1677ff; }
.search-btn {
  height: 36px;
  padding: 0 22px;
  border: none;
  border-radius: 18px;
  background: #1677ff;
  color: #fff;
  font-size: 13px;
  cursor: pointer;
}
.search-btn:hover { background: #3d8cff; }
.hot-tags {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  padding: 0 20px;
  max-width: 960px;
  margin: 0 auto 8px;
}
.hot-tags .label { font-size: 13px; color: #8a93a6; }
.hot-tags .tag {
  font-size: 12px;
  color: #4b5565;
  background: #fff;
  border: 1px solid #eef0f5;
  border-radius: 12px;
  padding: 3px 12px;
  cursor: pointer;
}
.hot-tags .tag:hover { color: #1677ff; border-color: #b4d6ff; }
.hot-tags .tag.on { color: #fff; background: #1677ff; border-color: #1677ff; }
.result-meta { max-width: 960px; margin: 8px auto 0; padding: 0 20px; font-size: 13px; color: #8a93a6; }
.product-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 14px;
  max-width: 960px;
  margin: 12px auto 0;
  padding: 0 20px;
}
.product-card {
  display: flex;
  gap: 12px;
  background: #fff;
  border-radius: 10px;
  padding: 12px;
  border: 1px solid #eef0f5;
}
.product-thumb {
  width: 92px;
  height: 92px;
  border-radius: 8px;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 30px;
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
.product-info { flex: 1; display: flex; flex-direction: column; min-width: 0; }
.product-code { font-size: 12px; color: #1677ff; margin-top: 3px; }
.product-name {
  font-size: 14px;
  color: #2b3648;
  line-height: 1.5;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.product-meta { margin-top: 6px; display: flex; gap: 6px; }
.product-foot {
  margin-top: auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-top: 8px;
}
.price { font-size: 16px; font-weight: 700; color: #e5484d; }
.add-btn {
  height: 28px;
  padding: 0 12px;
  border: none;
  border-radius: 14px;
  background: linear-gradient(135deg, #1677ff, #4e9bff);
  color: #fff;
  font-size: 12px;
  cursor: pointer;
}
.add-btn:hover { filter: brightness(1.06); }
.empty { text-align: center; margin-top: 80px; color: #333; font-size: 15px; }
.empty .muted { color: #9aa3b5; font-size: 13px; margin-top: 8px; }
</style>
