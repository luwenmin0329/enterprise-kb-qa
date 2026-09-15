<template>
  <AdminNav>
    <h2 class="page-title">统计面板</h2>
    <el-radio-group v-model="dateRange" size="small" class="range" @change="loadAll">
      <el-radio-button value="7d">近7天</el-radio-button>
      <el-radio-button value="30d">近30天</el-radio-button>
      <el-radio-button value="90d">近90天</el-radio-button>
    </el-radio-group>

    <!-- 概览卡片（SDD 3.7.3） -->
    <div class="cards">
      <div class="card">
        <div class="num">{{ overview.total_chats }}</div>
        <div class="label">问答总量</div>
      </div>
      <div class="card">
        <div class="num">{{ overview.bad_feedback_count }}</div>
        <div class="label">差评数（错误反馈）</div>
      </div>
      <div class="card">
        <div class="num">{{ overview.confidence_dist.high }}</div>
        <div class="label">高置信问答</div>
      </div>
      <div class="card">
        <div class="num">{{ overview.confidence_dist.low }}</div>
        <div class="label">低置信问答（转人工/复核）</div>
      </div>
    </div>

    <div class="charts">
      <div class="chart-box">
        <div class="chart-title">置信度分布</div>
        <div ref="confChart" class="chart" />
      </div>
      <div class="chart-box">
        <div class="chart-title">高频问题 TOP</div>
        <div ref="topChart" class="chart" />
      </div>
      <div class="chart-box full">
        <div class="chart-title">工具调用统计</div>
        <div ref="toolChart" class="chart" />
      </div>
    </div>
  </AdminNav>
</template>

<script setup>
import { onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import * as echarts from 'echarts'
import AdminNav from '../../components/AdminNav.vue'
import { statsOverview, statsTopQuestions, statsToolUsage } from '../../api/admin'

const dateRange = ref('7d')
const overview = reactive({ total_chats: 0, bad_feedback_count: 0, confidence_dist: { high: 0, mid: 0, low: 0 } })
const confChart = ref(null)
const topChart = ref(null)
const toolChart = ref(null)
let charts = []

function renderConf(dist) {
  const el = confChart.value
  if (!el) return
  const c = echarts.init(el)
  c.setOption({
    tooltip: { trigger: 'item' },
    series: [{
      type: 'pie', radius: ['40%', '68%'],
      data: [
        { name: '高置信(>0.7)', value: dist.high, itemStyle: { color: '#1c9d55' } },
        { name: '中置信(0.4-0.7)', value: dist.mid, itemStyle: { color: '#f0a020' } },
        { name: '低置信(<0.4)', value: dist.low, itemStyle: { color: '#d03050' } }
      ],
      label: { formatter: '{b}: {c}' }
    }]
  })
  charts.push(c)
}

function renderTop(list) {
  const el = topChart.value
  if (!el) return
  const c = echarts.init(el)
  const names = list.map((x) => (x.query.length > 12 ? x.query.slice(0, 12) + '…' : x.query))
  c.setOption({
    tooltip: { trigger: 'axis' },
    grid: { left: 10, right: 20, top: 10, bottom: 30, containLabel: true },
    xAxis: { type: 'category', data: names, axisLabel: { interval: 0, rotate: 20, fontSize: 11 } },
    yAxis: { type: 'value' },
    series: [{ type: 'bar', data: list.map((x) => x.count), itemStyle: { color: '#1677ff' }, barWidth: 18 }]
  })
  charts.push(c)
}

function renderTool(list) {
  const el = toolChart.value
  if (!el) return
  const c = echarts.init(el)
  c.setOption({
    tooltip: { trigger: 'axis' },
    grid: { left: 40, right: 20, top: 10, bottom: 30 },
    xAxis: { type: 'value' },
    yAxis: { type: 'category', data: list.map((x) => x.tool), inverse: true },
    series: [{ type: 'bar', data: list.map((x) => x.count), itemStyle: { color: '#4e9bff' }, barWidth: 16 }]
  })
  charts.push(c)
}

async function loadAll() {
  try {
    const [ov, top, tool] = await Promise.all([
      statsOverview(dateRange.value),
      statsTopQuestions(10),
      statsToolUsage()
    ])
    Object.assign(overview, ov.data)
    renderConf(ov.data.confidence_dist)
    renderTop(top.data.question_list)
    renderTool(tool.data.tool_stats)
  } catch (e) { /* 拦截器已提示 */ }
}

onMounted(loadAll)
onBeforeUnmount(() => charts.forEach((c) => c.dispose()))
</script>

<style scoped>
.page-title { margin: 0 0 16px; font-size: 18px; }
.range { margin-bottom: 16px; }
.cards { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-bottom: 18px; }
.card { background: #fff; border-radius: 10px; padding: 18px; text-align: center; box-shadow: 0 2px 8px rgba(31,42,68,0.05); }
.num { font-size: 30px; font-weight: 700; color: #2c3a5c; }
.label { font-size: 13px; color: #8a93a6; margin-top: 6px; }
.charts { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
.chart-box { background: #fff; border-radius: 10px; padding: 14px; box-shadow: 0 2px 8px rgba(31,42,68,0.05); }
.chart-box.full { grid-column: 1 / -1; }
.chart-title { font-size: 14px; color: #2c3a5c; margin-bottom: 8px; }
.chart { height: 280px; }
</style>
