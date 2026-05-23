<template>
  <el-dialog
    :model-value="visible"
    width="900px"
    :title="data.name || '基金详情'"
    :close-on-click-modal="false"
    @update:model-value="$emit('update:visible', $event)"
    @opened="loadData"
  >
    <div v-loading="loading">
      <template v-if="!loading && data.latest_nav">
        <!-- 指标卡片 -->
        <el-row :gutter="16" class="indicator-row">
          <el-col :span="4">
            <div class="indicator-card">
              <div class="indicator-label">最新净值</div>
              <div class="indicator-value">{{ data.latest_nav }}</div>
            </div>
          </el-col>
          <el-col :span="4">
            <div class="indicator-card">
              <div class="indicator-label">日涨跌幅</div>
              <div class="indicator-value" :style="{ color: data.daily_change_pct >= 0 ? '#f56c6c' : '#67c23a' }">
                {{ data.daily_change_pct >= 0 ? '+' : '' }}{{ data.daily_change_pct }}%
              </div>
              <div class="indicator-hint" v-if="data.price_type === 'realtime'">实时估值</div>
            </div>
          </el-col>
          <el-col :span="4">
            <div class="indicator-card">
              <div class="indicator-label">52周最高</div>
              <div class="indicator-value red">{{ data.high_52w }}</div>
            </div>
          </el-col>
          <el-col :span="4">
            <div class="indicator-card">
              <div class="indicator-label">52周最低</div>
              <div class="indicator-value green">{{ data.low_52w }}</div>
            </div>
          </el-col>
          <el-col :span="4">
            <div class="indicator-card">
              <div class="indicator-label">最大回撤</div>
              <div class="indicator-value green">{{ data.max_drawdown_1y }}%</div>
            </div>
          </el-col>
          <el-col :span="4">
            <div class="indicator-card">
              <div class="indicator-label">当前回撤</div>
              <div class="indicator-value green">{{ data.current_drawdown }}%</div>
            </div>
          </el-col>
        </el-row>

        <!-- 时间范围切换 -->
        <div class="range-switch">
          <el-radio-group v-model="range" size="small" @change="renderChart">
            <el-radio-button value="3m">3个月</el-radio-button>
            <el-radio-button value="1y">1年</el-radio-button>
            <el-radio-button value="3y">3年</el-radio-button>
          </el-radio-group>
        </div>

        <!-- 净值走势图 -->
        <div ref="chartRef" class="chart-box"></div>
      </template>
      <el-empty v-else-if="!loading" description="暂无数据" />
    </div>
  </el-dialog>
</template>

<script setup>
import { ref, nextTick } from "vue";
import axios from "axios";
import * as echarts from "echarts";

const props = defineProps({
  visible: Boolean,
  fundCode: { type: String, default: "" },
});

defineEmits(["update:visible"]);

const loading = ref(false);
const data = ref({});
const range = ref("1y");
const chartRef = ref(null);
let chartInstance = null;

async function loadData() {
  if (!props.fundCode) return;
  loading.value = true;
  try {
    const res = await axios.get("/api/fund/detail", { params: { code: props.fundCode } });
    data.value = res.data;
    await nextTick();
    renderChart();
  } catch {
    data.value = {};
  } finally {
    loading.value = false;
  }
}

function filterNavList() {
  const navs = data.value.nav_list || [];
  if (!navs.length) return [];
  const now = new Date(navs[navs.length - 1].date);
  let days;
  if (range.value === "3m") days = 90;
  else if (range.value === "1y") days = 365;
  else days = 365 * 3;

  const cutoff = new Date(now.getTime() - days * 24 * 60 * 60 * 1000);
  return navs.filter((item) => new Date(item.date) >= cutoff);
}

function renderChart() {
  const navs = filterNavList();
  if (!chartRef.value || !navs.length) return;

  if (chartInstance) chartInstance.dispose();
  chartInstance = echarts.init(chartRef.value);

  const baseNav = navs[0].nav;
  const dates = navs.map((d) => d.date);
  const pcts = navs.map((d) => +(d.nav / baseNav - 1) * 100);
  const maxPct = Math.max(...pcts);
  const minPct = Math.min(...pcts);
  const highIdx = pcts.indexOf(maxPct);
  const lowIdx = pcts.indexOf(minPct);
  const isPositive = pcts[pcts.length - 1] >= 0;
  const lineColor = isPositive ? "#f56c6c" : "#67c23a";
  const areaTop = isPositive ? "rgba(245,108,108,0.25)" : "rgba(103,194,58,0.25)";
  const areaBot = isPositive ? "rgba(245,108,108,0.02)" : "rgba(103,194,58,0.02)";

  chartInstance.setOption({
    tooltip: {
      trigger: "axis",
      formatter: (params) => `${params[0].axisValue}<br/>收益率 ${params[0].value.toFixed(2)}%`,
    },
    grid: { left: 65, right: 30, top: 20, bottom: 40 },
    xAxis: {
      type: "category",
      data: dates,
      axisLabel: { formatter: (v) => v.slice(5) },
    },
    yAxis: {
      type: "value",
      axisLabel: { formatter: "{value}%" },
      splitLine: { lineStyle: { type: "dashed" } },
    },
    series: [{
      type: "line",
      data: pcts,
      smooth: true,
      symbol: "none",
      lineStyle: { color: lineColor, width: 2 },
      areaStyle: {
        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: areaTop },
          { offset: 1, color: areaBot },
        ]),
      },
      markPoint: {
        symbol: "pin",
        symbolSize: 36,
        data: [
          { name: "最高", coord: [dates[highIdx], pcts[highIdx]], value: pcts[highIdx].toFixed(2) + "%", itemStyle: { color: "#f56c6c" } },
          { name: "最低", coord: [dates[lowIdx], pcts[lowIdx]], value: pcts[lowIdx].toFixed(2) + "%", itemStyle: { color: "#67c23a" } },
        ],
        label: { formatter: "{b}\n{c}" },
      },
    }],
  });
}
</script>

<style scoped>
.indicator-row {
  margin-bottom: 16px;
}
.indicator-card {
  text-align: center;
  padding: 10px 4px;
  background: #f5f7fa;
  border-radius: 6px;
}
.indicator-label {
  font-size: 12px;
  color: #909399;
  margin-bottom: 4px;
}
.indicator-value {
  font-size: 15px;
  font-weight: 600;
  color: #303133;
}
.indicator-value.red { color: #f56c6c; }
.indicator-value.green { color: #67c23a; }
.indicator-hint {
  font-size: 10px;
  color: #909399;
  margin-top: 2px;
}

.range-switch {
  display: flex;
  justify-content: center;
  margin-bottom: 12px;
}

.chart-box {
  width: 100%;
  height: 360px;
}
</style>