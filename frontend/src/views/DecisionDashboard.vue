<template>
  <div class="dashboard">
    <!-- 输入区 -->
    <el-card class="input-card">
      <template #header>
        <span class="card-title">基金决策看板</span>
      </template>
      <div class="input-row">
        <el-input
          v-model="fundCode"
          placeholder="请输入基金代码，如 000001"
          style="width: 240px"
          clearable
          @keyup.enter="doDiagnose"
        />
        <el-button type="primary" :loading="loading" @click="doDiagnose">
          诊断
        </el-button>
      </div>
    </el-card>

    <!-- 结果区 -->
    <div v-if="result" class="result-area">
      <!-- 基本信息卡片 -->
      <el-card class="info-card">
        <template #header>
          <span>{{ result.name || result.code }}</span>
          <el-tag :type="signalType" class="signal-tag">
            {{ result.signal }}
          </el-tag>
        </template>
        <el-descriptions :column="3" border>
          <el-descriptions-item label="基金代码">{{ result.code }}</el-descriptions-item>
          <el-descriptions-item label="最新净值">{{ result.latest_nav }}</el-descriptions-item>
          <el-descriptions-item label="5日均线">{{ result.ma5 }}</el-descriptions-item>
          <el-descriptions-item label="20日均线">{{ result.ma20 }}</el-descriptions-item>
          <el-descriptions-item label="当前回撤">
            <span :style="{ color: drawdownColor }">{{ result.current_drawdown }}%</span>
          </el-descriptions-item>
          <el-descriptions-item label="历史最大回撤">{{ result.max_drawdown }}%</el-descriptions-item>
          <el-descriptions-item label="均线方向">
            <el-tag :type="maDirectionType" size="small">{{ result.ma_direction }}</el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="容忍回撤阈值">{{ result.tolerance_drawdown }}%</el-descriptions-item>
          <el-descriptions-item label="信号">
            <el-tag :type="signalType">{{ result.signal }}</el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="当前收益">{{ result.profit_pct }}%</el-descriptions-item>
        </el-descriptions>
      </el-card>

      <!-- 预警信息 -->
      <el-card v-if="result.profit_warning" class="warning-card">
        <template #header>
          <span>利润安全垫预警</span>
        </template>
        <el-alert
          :type="result.signal === '止盈保护' ? 'error' : (result.profit_warning === '安全' ? 'success' : 'warning')"
          :title="result.profit_warning"
          show-icon
          :closable="false"
        />
      </el-card>

      <!-- 卖出操作按钮 -->
      <el-button type="danger" size="large" @click="openSellDialog">
        我要卖出
      </el-button>
    </div>

    <!-- 卖出引导弹窗 -->
    <el-dialog
      v-model="sellDialogVisible"
      title="卖出决策引导"
      width="640px"
      :close-on-click-modal="false"
      @closed="resetSellDialog"
    >
      <el-steps :active="sellStep" align-center finish-status="success">
        <el-step title="回顾计划" />
        <el-step title="信号核验" />
        <el-step title="意向记录" />
      </el-steps>

      <div class="step-content">
        <!-- 步骤1：回顾计划 -->
        <div v-show="sellStep === 0">
          <el-form :model="planForm" label-width="100px" class="step-form">
            <el-form-item label="持有周期" required>
              <el-input
                v-model="planForm.holdPeriod"
                placeholder="如：6个月"
                maxlength="20"
              />
            </el-form-item>
            <el-form-item label="收益目标" required>
              <el-input
                v-model="planForm.profitTarget"
                placeholder="如：15%"
                maxlength="20"
              />
            </el-form-item>
          </el-form>
        </div>

        <!-- 步骤2：信号核验 -->
        <div v-show="sellStep === 1">
          <!-- 无卖出信号 -->
          <div v-if="checkSignal && checkSignal === '持有'" class="no-signal-warn">
            <el-alert
              type="error"
              title="当前无卖出信号，你正在情绪化交易"
              :closable="false"
              show-icon
            />
            <p class="reason-label">请认真写下三个卖出理由：</p>
            <el-input
              v-model="sellReasons[0]"
              type="textarea"
              :rows="2"
              placeholder="理由一"
              class="reason-input"
            />
            <el-input
              v-model="sellReasons[1]"
              type="textarea"
              :rows="2"
              placeholder="理由二"
              class="reason-input"
            />
            <el-input
              v-model="sellReasons[2]"
              type="textarea"
              :rows="2"
              placeholder="理由三"
              class="reason-input"
            />
          </div>

          <!-- 有卖出信号 -->
          <div v-else-if="checkSignal">
            <el-alert
              type="info"
              title="当前触发卖出信号，请确认执行计划"
              :closable="false"
              show-icon
            />
            <p class="trigger-rule">
              触发规则：{{ checkSignal === '止盈保护' ? `当前回撤 ${result.current_drawdown}% 超过容忍阈值 ${result.tolerance_drawdown}%` : '最新净值低于20日均线且均线方向向下' }}
            </p>
            <el-input
              v-model="executionPlan"
              type="textarea"
              :rows="4"
              placeholder="请输入执行计划（如：在收盘前按市价赎回全部份额）"
            />
          </div>

          <!-- 加载中 -->
          <div v-else class="loading-signal">
            <el-icon class="is-loading"><Loading /></el-icon>
            <span>正在获取最新信号...</span>
          </div>
        </div>

        <!-- 步骤3：意向记录 -->
        <div v-show="sellStep === 2">
          <el-alert
            type="success"
            title="卖出意向已记录，请在今日 14:50-15:00 最终确认"
            :closable="false"
            show-icon
          />
          <p class="stat-text" v-if="recoveryProbability != null">历史类似回撤后5日上涨概率约 {{ recoveryProbability }}%</p>
        </div>
      </div>

      <template #footer>
        <el-button v-if="sellStep > 0" @click="sellStep--">上一步</el-button>
        <el-button
          v-if="sellStep < 2"
          type="primary"
          :disabled="!canNextStep"
          @click="goNextStep"
        >
          下一步
        </el-button>
        <el-button v-if="sellStep === 2" type="primary" @click="sellDialogVisible = false">
          关闭
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed } from "vue";
import axios from "axios";
import { ElMessage } from "element-plus";
import { Loading } from "@element-plus/icons-vue";

const fundCode = ref("");
const loading = ref(false);
const result = ref(null);

const signalType = computed(() => {
  const map = { "持有": "success", "卖出信号": "danger", "止盈保护": "warning" };
  return map[result.value?.signal] || "info";
});

const maDirectionType = computed(() => {
  const map = { "向上": "success", "向下": "danger", "走平": "warning" };
  return map[result.value?.ma_direction] || "info";
});

const drawdownColor = computed(() => {
  const dd = result.value?.current_drawdown || 0;
  if (dd > 10) return "#f56c6c";
  if (dd > 5) return "#e6a23c";
  return "#67c23a";
});

async function doDiagnose() {
  const code = fundCode.value.trim();
  if (!code) {
    ElMessage.warning("请输入基金代码");
    return;
  }
  if (!/^\d{6}$/.test(code)) {
    ElMessage.warning("请输入6位数字基金代码");
    return;
  }

  loading.value = true;
  result.value = null;

  try {
    const [drawdownRes, checkRes] = await Promise.all([
      axios.get("/api/fund/drawdown", { params: { code, profit: 15 } }),
      axios.get("/api/decision/check", { params: { code, profit: 15 } }),
    ]);

    result.value = {
      ...drawdownRes.data,
      profit_warning: checkRes.data.profit_warning,
    };
    ElMessage.success("诊断完成");
  } catch (e) {
    const msg = e.response?.data?.error || e.message || "请求失败";
    ElMessage.error(`诊断失败：${msg}`);
  } finally {
    loading.value = false;
  }
}

// ========== 卖出引导弹窗 ==========
const sellDialogVisible = ref(false);
const sellStep = ref(0);

const planForm = ref({
  holdPeriod: "",
  profitTarget: "",
});

const checkSignal = ref(null);
const recoveryProbability = ref(null);
const sellReasons = ref(["", "", ""]);
const executionPlan = ref("");

const canNextStep = computed(() => {
  if (sellStep.value === 0) {
    return planForm.value.holdPeriod.trim() !== "" && planForm.value.profitTarget.trim() !== "";
  }
  if (sellStep.value === 1) {
    if (checkSignal.value === "持有") {
      return sellReasons.value.every((r) => r.trim() !== "");
    }
    return executionPlan.value.trim() !== "";
  }
  return false; // 步骤3没有"下一步"
});

function openSellDialog() {
  sellStep.value = 0;
  checkSignal.value = null;
  recoveryProbability.value = null;
  planForm.value = { holdPeriod: "", profitTarget: "" };
  sellReasons.value = ["", "", ""];
  executionPlan.value = "";
  sellDialogVisible.value = true;
}

function resetSellDialog() {
  sellStep.value = 0;
  checkSignal.value = null;
  recoveryProbability.value = null;
}

async function goNextStep() {
  if (sellStep.value === 0) {
    sellStep.value = 1;
    // 自动调用决策接口获取当前信号
    checkSignal.value = null;
    try {
      const res = await axios.get("/api/decision/check", {
        params: { code: fundCode.value.trim(), profit: 15 },
      });
      checkSignal.value = res.data.signal;
      recoveryProbability.value = res.data.recovery_probability;
    } catch {
      ElMessage.error("获取信号失败，请重试");
      sellStep.value = 0;
    }
  } else if (sellStep.value === 1) {
    sellStep.value = 2;
  }
}
</script>

<style scoped>
.dashboard {
  max-width: 900px;
  margin: 0 auto;
  padding: 24px;
}

.input-card {
  margin-bottom: 24px;
}

.card-title {
  font-size: 18px;
  font-weight: 600;
}

.input-row {
  display: flex;
  align-items: center;
  gap: 16px;
}

.result-area {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.signal-tag {
  margin-left: 12px;
}

/* 弹窗步骤内容 */
.step-content {
  margin-top: 32px;
  min-height: 200px;
}

.step-form {
  max-width: 400px;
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