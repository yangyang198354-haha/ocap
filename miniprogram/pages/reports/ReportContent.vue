<template>
  <view class="wb">
    <UiState v-if="loading || failed" :loading="loading" :error="failed" @retry="load" />
    <template v-else-if="report">
      <view class="ui-between ui-section">
        <text class="wb-title">{{ label(report) }} 报表</text>
        <view class="ui-inline" @click="masked=!masked">{{ masked ? '显示金额' : '隐藏金额' }}</view>
      </view>
      <view class="wb-card">
        <view class="wb-note">{{ report.account_name || (accountId ? '所选账户' : '全部账户') }}</view>
        <view class="ui-heading">期末结余：<text class="ui-number">{{ money(report.closing_balance) }}</text></view>
        <view class="ui-help">期初结余：{{ money(report.opening_balance) }}</view>
        <view class="ui-between"><text>收入合计：{{ money(report.total_income) }}</text><text>支出合计：{{ money(report.total_expense) }}</text></view>
        <view v-if="report.legacy" class="ui-help">旧口径（未重算），请勿与新口径直接比较。</view>
        <view v-if="report.stale" class="ui-help">已过期，待重新生成。当前显示上次汇总结果。</view>
      </view>
      <view class="ui-between ui-section"><text class="wb-title">收支明细</text><text class="wb-note">{{ rows.length }} 笔</text></view>
      <view class="wb-card">
        <LedgerRows v-if="rows.length" :rows="rows.slice(0,limit)" :masked="masked" group />
        <UiState v-else message="本期暂无明细" />
        <button v-if="limit<rows.length" class="wb-button small" @click="limit+=30">加载更多</button>
      </view>
    </template>
  </view>
</template>
<script setup>
import { computed,onMounted,ref } from 'vue'
import { api } from '@/utils/api'
import { cash } from '@/utils/workbench'
import UiState from '@/components/UiState.vue'
import LedgerRows from './LedgerRows.vue'
const props=defineProps({reportId:[Number,String],accountId:[Number,String],initialMask:Boolean})
const masked=ref(props.initialMask),loading=ref(false),report=ref(null),failed=ref(''),limit=ref(30)
const rows=computed(()=>(report.value?.detail||[]).map((entry,i)=>({
  id:i+1, account_name:report.value.account_name || '', ...entry
})).sort((a,b)=>String(b.occurred_on).localeCompare(a.occurred_on)||b.id-a.id))
const label=r=>r.period_type==='YEAR'?r.year+' 年度':r.year+' 年第 '+r.quarter+' 季度'
const money=v=>masked.value?'••••••':cash(v)
async function load() {
  if (loading.value) return
  loading.value=true
  failed.value=''
  try { report.value=await api.report(props.reportId,props.accountId) }
  catch { failed.value='报表不存在或暂时无法查看' }
  finally { loading.value=false }
}
onMounted(load)
</script>
