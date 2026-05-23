<template>
  <div class="portfolio-dashboard">
    <div class="page-header">
      <h2>持仓看板</h2>
      <div class="header-actions">
        <el-button @click="openSettingsDialog">设置</el-button>
        <el-button type="primary" @click="openAddDialog">新增持仓</el-button>
      </div>
    </div>

    <!-- 组合概况 -->
    <el-card v-if="summary" class="summary-card">
      <template #header><span class="card-title">组合概况</span></template>
      <el-row :gutter="20">
        <el-col :span="6">
          <div class="stat-item">
            <div class="stat-label">总市值</div>
            <div class="stat-value">{{ summary.total_market_value.toLocaleString() }}</div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="stat-item">
            <div class="stat-label">总成本</div>
            <div class="stat-value">{{ summary.total_cost.toLocaleString() }}</div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="stat-item">
            <div class="stat-label">总盈亏</div>
            <div
              class="stat-value"
              :style="{ color: summary.total_profit >= 0 ? '#f56c6c' : '#67c23a' }"
            >
              {{ summary.total_profit >= 0 ? '+' : '' }}{{ summary.total_profit.toLocaleString() }}
            </div>
          </div>
        </el-col>
        <el-col :span="6">
          <div class="stat-item">
            <div class="stat-label">总盈亏比例</div>
            <div
              class="stat-value"
              :style="{ color: summary.total_profit_pct >= 0 ? '#f56c6c' : '#67c23a' }"
            >
              {{ summary.total_profit_pct >= 0 ? '+' : '' }}{{ summary.total_profit_pct }}%
            </div>
          </div>
        </el-col>
      </el-row>
    </el-card>

    <!-- 持仓明细表格 -->
    <el-card class="table-card">
      <template #header>
        <div class="table-header-row">
          <span class="card-title">持仓明细</span>
          <el-input
            v-model="searchKeyword"
            placeholder="搜索基金名称 / 代码"
            clearable
            style="width: 240px"
            size="small"
          />
        </div>
      </template>
      <el-table
        :data="filteredHoldings"
        style="width: 100%"
        @row-click="showFundDetail"
        v-loading="loading"
        @sort-change="handleSort"
      >
        <el-table-column prop="fund_name" label="基金名称" />
        <el-table-column prop="fund_code" label="代码" width="100" />
        <el-table-column label="今日涨跌幅" width="110" sortable="custom" prop="daily_change_pct">
          <template #default="{ row }">
            <span :style="{ color: row.daily_change_pct >= 0 ? '#f56c6c' : '#67c23a' }">
              {{ row.daily_change_pct >= 0 ? '+' : '' }}{{ row.daily_change_pct }}%
            </span>
          </template>
        </el-table-column>
        <el-table-column label="成本总金额" width="110">
          <template #default="{ row }">
            {{ (row.avg_cost * row.shares).toFixed(2) }}
          </template>
        </el-table-column>
        <el-table-column label="现价总金额" width="110">
          <template #default="{ row }">
            {{ (row.latest_nav * row.shares).toFixed(2) }}
          </template>
        </el-table-column>
        <el-table-column label="盈亏金额" width="110" sortable="custom" prop="profit">
          <template #default="{ row }">
            <span :style="{ color: row.profit >= 0 ? '#f56c6c' : '#67c23a' }">
              {{ row.profit >= 0 ? '+' : '' }}{{ row.profit }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="盈亏比例" width="100" sortable="custom" prop="profit_pct">
          <template #default="{ row }">
            <span :style="{ color: row.profit_pct >= 0 ? '#f56c6c' : '#67c23a' }">
              {{ row.profit_pct >= 0 ? '+' : '' }}{{ row.profit_pct }}%
            </span>
          </template>
        </el-table-column>
        <el-table-column label="决策信号" width="110">
          <template #default="{ row }">
            <el-tag :type="signalTagType(row.signal)">{{ row.signal }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="回撤" width="80">
          <template #default="{ row }">
            {{ row.current_drawdown }}%
          </template>
        </el-table-column>
        <el-table-column label="操作" width="200">
          <template #default="{ row }">
            <el-button type="primary" size="small" link @click.stop="openFundDetail(row.fund_code)">
              详情
            </el-button>
            <el-button type="warning" size="small" link @click.stop="openEditDialog(row)">
              编辑
            </el-button>
            <el-button type="danger" size="small" @click.stop="deleteHolding(row.id)">
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 设置弹窗 -->
    <el-dialog v-model="settingsVisible" title="系统设置" width="420px">
      <el-form label-width="110px">
        <el-form-item label="止损线 (%)">
          <el-input-number
            v-model="stopLossPct"
            :min="-30"
            :max="0"
            :precision="1"
            :step="0.5"
            style="width: 100%"
          />
        </el-form-item>
      </el-form>
      <div class="settings-hint">当盈利百分比低于止损线时触发"止损保护"信号</div>
      <template #footer>
        <el-button @click="settingsVisible = false">取消</el-button>
        <el-button type="primary" @click="saveSettings">保存</el-button>
      </template>
    </el-dialog>

    <!-- 新增持仓弹窗 -->
    <el-dialog v-model="addDialogVisible" title="新增持仓" width="480px">
      <el-form :model="addForm" label-width="100px">
        <el-form-item label="基金代码" required>
          <el-input v-model="addForm.fund_code" placeholder="如 000001" maxlength="6" />
        </el-form-item>
        <el-form-item label="基金名称" required>
          <el-input v-model="addForm.fund_name" placeholder="如 华夏成长混合" />
        </el-form-item>
        <el-form-item label="持有份额" required>
          <el-input-number v-model="addForm.shares" :min="0" :precision="2" style="width: 100%" />
        </el-form-item>
        <el-form-item label="成本价" required>
          <el-input-number v-model="addForm.avg_cost" :min="0" :precision="4" style="width: 100%" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="addDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="addLoading" @click="submitAddHolding">
          确认新增
        </el-button>
      </template>
    </el-dialog>

    <!-- 编辑持仓弹窗 -->
    <el-dialog v-model="editDialogVisible" title="编辑持仓" width="480px">
      <el-form :model="editForm" label-width="100px">
        <el-form-item label="基金代码" required>
          <el-input v-model="editForm.fund_code" placeholder="如 000001" maxlength="6" />
        </el-form-item>
        <el-form-item label="基金名称" required>
          <el-input v-model="editForm.fund_name" placeholder="如 华夏成长混合" />
        </el-form-item>
        <el-form-item label="持有份额" required>
          <el-input-number v-model="editForm.shares" :min="0" :precision="2" style="width: 100%" />
        </el-form-item>
        <el-form-item label="成本价" required>
          <el-input-number v-model="editForm.avg_cost" :min="0" :precision="4" style="width: 100%" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="editLoading" @click="submitEditHolding">
          保存修改
        </el-button>
      </template>
    </el-dialog>

    <!-- 基金详情弹窗 -->
    <el-dialog
      v-model="detailDialogVisible"
      :title="detailData.name || detailData.fund_code || '基金详情'"
      width="700px"
      :close-on-click-modal="false"
    >
      <div v-if="detailLoading" class="detail-loading">
        <el-icon class="is-loading"><Loading /></el-icon>
        <span>正在获取诊断数据...</span>
      </div>
      <div v-else-if="detailData.signal">
        <el-card>
          <el-descriptions :column="3" border>
            <el-descriptions-item label="基金名称">{{ detailData.name || detailData.fund_code }}</el-descriptions-item>
            <el-descriptions-item label="持有份额">{{ detailData.shares }}</el-descriptions-item>
            <el-descriptions-item label="最新净值">{{ detailData.latest_nav }}</el-descriptions-item>
            <el-descriptions-item label="成本净值">{{ detailData.avg_cost }}</el-descriptions-item>
            <el-descriptions-item label="盈亏比例">
              <span :style="{ color: detailData.profit_pct >= 0 ? '#f56c6c' : '#67c23a' }">
                {{ detailData.profit_pct >= 0 ? '+' : '' }}{{ detailData.profit_pct }}%
              </span>
            </el-descriptions-item>
            <el-descriptions-item label="5日均线">{{ detailData.ma5 }}</el-descriptions-item>
            <el-descriptions-item label="20日均线">{{ detailData.ma20 }}</el-descriptions-item>
            <el-descriptions-item label="当前回撤">{{ detailData.current_drawdown }}%</el-descriptions-item>
            <el-descriptions-item label="历史最大回撤">{{ detailData.max_drawdown }}%</el-descriptions-item>
            <el-descriptions-item label="均线方向">
              <el-tag :type="maDirTag(detailData.ma_direction)" size="small">{{ detailData.ma_direction }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="信号">
              <el-tag :type="signalTagType(detailData.signal)">{{ detailData.signal }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="容忍阈值">{{ detailData.tolerance_drawdown }}%</el-descriptions-item>
            <el-descriptions-item label="利润安全垫">{{ detailData.profit_warning }}</el-descriptions-item>
          </el-descriptions>
        </el-card>
        <div class="detail-sell-btn">
          <el-button type="danger" @click="openSellFromDetail">我要卖出</el-button>
        </div>

        <!-- 嵌套的冷静室弹窗 -->
        <el-dialog
          v-model="nestedSellVisible"
          title="卖出决策引导"
          width="600px"
          :close-on-click-modal="false"
          @closed="resetSellSteps"
        >
          <el-steps :active="sellStep" align-center finish-status="success">
            <el-step title="回顾计划" />
            <el-step title="信号核验" />
            <el-step title="意向记录" />
          </el-steps>
          <div class="step-content">
            <div v-show="sellStep === 0">
              <el-form :model="planForm" label-width="100px">
                <el-form-item label="持有周期" required>
                  <el-input v-model="planForm.holdPeriod" placeholder="如：6个月" maxlength="20" />
                </el-form-item>
                <el-form-item label="收益目标" required>
                  <el-input v-model="planForm.profitTarget" placeholder="如：15%" maxlength="20" />
                </el-form-item>
              </el-form>
            </div>
            <div v-show="sellStep === 1">
              <div v-if="sellCheckSignal === '持有'" class="no-signal-warn">
                <el-alert type="error" title="当前无卖出信号，你正在情绪化交易" :closable="false" show-icon />
                <p class="reason-label">请认真写下三个卖出理由：</p>
                <el-input v-model="sellReasons[0]" type="textarea" :rows="2" placeholder="理由一" class="reason-input" />
                <el-input v-model="sellReasons[1]" type="textarea" :rows="2" placeholder="理由二" class="reason-input" />
                <el-input v-model="sellReasons[2]" type="textarea" :rows="2" placeholder="理由三" class="reason-input" />
              </div>
              <div v-else-if="sellCheckSignal">
                <el-alert type="info" title="当前触发卖出信号，请确认执行计划" :closable="false" show-icon />
                <p class="trigger-rule">
                  触发规则：{{ sellCheckSignal === '止盈保护' ? `当前回撤超过容忍阈值` : '最新净值低于20日均线且均线方向向下' }}
                </p>
                <el-input v-model="executionPlan" type="textarea" :rows="4" placeholder="请输入执行计划" />
              </div>
              <div v-else class="loading-signal">
                <el-icon class="is-loading"><Loading /></el-icon>
                <span>正在获取最新信号...</span>
              </div>
            </div>
            <div v-show="sellStep === 2">
              <el-alert type="success" title="卖出意向已记录，请在今日 14:50-15:00 最终确认" :closable="false" show-icon />
              <p class="stat-text" v-if="detailData.recovery_probability != null">
                历史类似回撤后5日上涨概率约 {{ detailData.recovery_probability }}%
              </p>
            </div>
          </div>
          <template #footer>
            <el-button v-if="sellStep > 0" @click="sellStep--">上一步</el-button>
            <el-button v-if="sellStep < 2" type="primary" :disabled="!canNextStep" @click="goSellNextStep">
              下一步
            </el-button>
            <el-button v-if="sellStep === 2" type="primary" @click="nestedSellVisible = false">关闭</el-button>
          </template>
        </el-dialog>
      </div>
    </el-dialog>

    <!-- 基金详情走势弹窗 -->
    <FundDetailDialog
      v-model:visible="fundDetailVisible"
      :fund-code="detailFundCode"
    />
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from "vue";
import axios from "axios";
import { ElMessage, ElMessageBox } from "element-plus";
import { Loading } from "@element-plus/icons-vue";
import FundDetailDialog from "./FundDetailDialog.vue";

const loading = ref(false);
const summary = ref(null);
const holdings = ref([]);

// 系统设置
const settingsVisible = ref(false);
const stopLossPct = ref(-10);

async function openSettingsDialog() {
  try {
    const res = await axios.get("/api/config");
    stopLossPct.value = res.data.stop_loss_pct;
  } catch {}
  settingsVisible.value = true;
}

async function saveSettings() {
  try {
    await axios.put("/api/config", {
      stop_loss_pct: stopLossPct.value,
    });
    ElMessage.success("设置已保存，刷新后生效");
    settingsVisible.value = false;
    await fetchPortfolio();
  } catch (e) {
    ElMessage.error("保存失败");
  }
}

// 基金详情弹窗
const fundDetailVisible = ref(false);
const detailFundCode = ref("");

function openFundDetail(code) {
  detailFundCode.value = code;
  fundDetailVisible.value = true;
}

// ========== 表格 ==========

function signalTagType(signal) {
  const map = { "持有": "success", "卖出信号": "danger", "止盈保护": "warning" };
  return map[signal] || "info";
}
function maDirTag(dir) {
  const map = { "向上": "success", "向下": "danger", "走平": "warning" };
  return map[dir] || "info";
}

// ========== 搜索和排序 ==========

const searchKeyword = ref("");
const sortProp = ref("");
const sortOrder = ref("");

function handleSort({ prop, order }) {
  sortProp.value = prop || "";
  sortOrder.value = order || "";
}

const filteredHoldings = computed(() => {
  let list = holdings.value;

  // 搜索过滤
  const kw = searchKeyword.value.trim().toLowerCase();
  if (kw) {
    list = list.filter(
      (h) =>
        h.fund_name.toLowerCase().includes(kw) ||
        h.fund_code.toLowerCase().includes(kw)
    );
  }

  // 排序
  if (sortProp.value && sortOrder.value) {
    const dir = sortOrder.value === "ascending" ? 1 : -1;
    list = [...list].sort((a, b) => {
      const va = a[sortProp.value] ?? 0;
      const vb = b[sortProp.value] ?? 0;
      return va > vb ? dir : va < vb ? -dir : 0;
    });
  }

  return list;
});

// ========== 新增持仓 ==========

const addDialogVisible = ref(false);
const addLoading = ref(false);
const addForm = reactive({
  fund_code: "",
  fund_name: "",
  shares: 0,
  avg_cost: 0,
});

function openAddDialog() {
  addForm.fund_code = "";
  addForm.fund_name = "";
  addForm.shares = 0;
  addForm.avg_cost = 0;
  addDialogVisible.value = true;
}

async function submitAddHolding() {
  if (!addForm.fund_code || !addForm.fund_name || addForm.shares <= 0 || addForm.avg_cost <= 0) {
    ElMessage.warning("请完整填写所有字段");
    return;
  }
  addLoading.value = true;
  try {
    await axios.post("/api/holdings", addForm);
    ElMessage.success("新增持仓成功");
    addDialogVisible.value = false;
    await fetchPortfolio();
  } catch (e) {
    ElMessage.error("新增失败：" + (e.response?.data?.error || e.message));
  } finally {
    addLoading.value = false;
  }
}

async function deleteHolding(id) {
  try {
    await ElMessageBox.confirm("确认删除该持仓？", "提示", { type: "warning" });
    await axios.delete(`/api/holdings/${id}`);
    ElMessage.success("已删除");
    await fetchPortfolio();
  } catch { /* 取消 */ }
}

// ========== 编辑持仓 ==========

const editDialogVisible = ref(false);
const editLoading = ref(false);
const editId = ref(null);
const editForm = reactive({
  fund_code: "",
  fund_name: "",
  shares: 0,
  avg_cost: 0,
});

function openEditDialog(row) {
  editId.value = row.id;
  editForm.fund_code = row.fund_code;
  editForm.fund_name = row.fund_name;
  editForm.shares = row.shares;
  editForm.avg_cost = row.avg_cost;
  editDialogVisible.value = true;
}

async function submitEditHolding() {
  if (!editForm.fund_code || !editForm.fund_name || editForm.shares <= 0 || editForm.avg_cost <= 0) {
    ElMessage.warning("请完整填写所有字段");
    return;
  }
  editLoading.value = true;
  try {
    await axios.put(`/api/holdings/${editId.value}`, editForm);
    ElMessage.success("修改成功");
    editDialogVisible.value = false;
    await fetchPortfolio();
  } catch (e) {
    ElMessage.error("修改失败：" + (e.response?.data?.error || e.message));
  } finally {
    editLoading.value = false;
  }
}

// ========== 基金详情弹窗 + 冷静室 ==========

const detailDialogVisible = ref(false);
const detailLoading = ref(false);
const detailData = ref({});

async function showFundDetail(row) {
  detailDialogVisible.value = true;
  detailLoading.value = true;
  try {
    const res = await axios.get("/api/decision/check", {
      params: { code: row.fund_code, profit: row.profit_pct },
    });
    detailData.value = { ...res.data, avg_cost: row.avg_cost, shares: row.shares };
  } catch {
    ElMessage.error("获取详情失败");
    detailDialogVisible.value = false;
  } finally {
    detailLoading.value = false;
  }
}

// 嵌套冷静室
const nestedSellVisible = ref(false);
const sellStep = ref(0);
const sellCheckSignal = ref(null);
const planForm = ref({ holdPeriod: "", profitTarget: "" });
const sellReasons = ref(["", "", ""]);
const executionPlan = ref("");

const canNextStep = computed(() => {
  if (sellStep.value === 0) {
    return planForm.value.holdPeriod.trim() !== "" && planForm.value.profitTarget.trim() !== "";
  }
  if (sellStep.value === 1) {
    if (sellCheckSignal.value === "持有") {
      return sellReasons.value.every((r) => r.trim() !== "");
    }
    return executionPlan.value.trim() !== "";
  }
  return false;
});

function openSellFromDetail() {
  sellStep.value = 0;
  sellCheckSignal.value = null;
  planForm.value = { holdPeriod: "", profitTarget: "" };
  sellReasons.value = ["", "", ""];
  executionPlan.value = "";
  nestedSellVisible.value = true;
}

function resetSellSteps() {
  sellStep.value = 0;
  sellCheckSignal.value = null;
}

async function goSellNextStep() {
  if (sellStep.value === 0) {
    sellStep.value = 1;
    sellCheckSignal.value = null;
    try {
      const res = await axios.get("/api/decision/check", {
        params: { code: detailData.value.code, profit: detailData.value.profit_pct },
      });
      sellCheckSignal.value = res.data.signal;
    } catch {
      ElMessage.error("获取信号失败");
      sellStep.value = 0;
    }
  } else if (sellStep.value === 1) {
    sellStep.value = 2;
  }
}

// ========== 数据加载 ==========

async function fetchPortfolio() {
  loading.value = true;
  try {
    const analysisRes = await axios.get("/api/portfolio/analysis");
    summary.value = analysisRes.data.summary;
    holdings.value = analysisRes.data.holdings;
  } catch (e) {
    ElMessage.error("加载失败：" + (e.response?.data?.error || e.message));
  } finally {
    loading.value = false;
  }
}

onMounted(fetchPortfolio);
</script>

<style scoped>
.portfolio-dashboard {
  max-width: 1100px;
  margin: 0 auto;
  padding: 24px;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.page-header h2 {
  margin: 0;
  font-size: 22px;
}

.header-actions {
  display: flex;
  gap: 8px;
}

.settings-hint {
  color: #909399;
  font-size: 13px;
  margin-top: -12px;
  padding-left: 110px;
}

.card-title {
  font-size: 16px;
  font-weight: 600;
}

.table-header-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.summary-card {
  margin-bottom: 20px;
}

.stat-item {
  text-align: center;
  padding: 8px 0;
}

.stat-label {
  font-size: 13px;
  color: #909399;
  margin-bottom: 6px;
}

.stat-value {
  font-size: 20px;
  font-weight: 600;
  color: #303133;
}

.table-card {
  margin-bottom: 20px;
}

.detail-loading {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 40px;
  color: #909399;
}

.detail-sell-btn {
  margin-top: 16px;
  text-align: center;
}

.step-content {
  margin-top: 24px;
  min-height: 180px;
}

.no-signal-warn .reason-label {
  margin: 16px 0 8px;
  font-weight: 500;
  color: #303133;
}
.reason-input {
  margin-bottom: 12px;
}
.trigger-rule {
  margin: 12px 0;
  color: #606266;
  font-size: 14px;
}
.loading-signal {
  display: flex;
  align-items: center;
  gap: 8px;
  color: #909399;
  font-size: 14px;
}
.stat-text {
  margin-top: 16px;
  color: #909399;
  font-size: 13px;
  text-align: center;
}
</style>