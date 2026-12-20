<template>
  <view>
    <view v-for="(entry,i) in rows" :key="entry.id || i">
      <view v-if="group && (!i || rows[i-1].occurred_on !== entry.occurred_on)" class="ui-label">{{ entry.occurred_on }}</view>
      <view class="ui-item movement" @click="selected = entry">
        <view class="ui-icon" :class="{ incoming: entry.direction === 'INCOME' }">{{ entry.direction === 'INCOME' ? '收' : '支' }}</view>
        <view class="ui-grow">
          <view>{{ entry.summary || type(entry) }}</view>
          <view class="wb-note">{{ group ? type(entry) : entry.occurred_on }} {{ entry.account_name }}</view>
        </view>
        <text class="ui-number" :class="{ incoming: entry.direction === 'INCOME' }">{{ amount(entry) }}</text>
      </view>
    </view>
    <UiSheet v-if="selected" title="收支详情" @close="selected = null">
      <view class="ui-heading ui-number">{{ amount(selected) }}</view>
      <view class="ui-help">{{ selected.occurred_on }} · {{ type(selected) }} {{ selected.account_name }}</view>
      <view>{{ selected.direction === 'INCOME' ? '来源说明' : '用途／事由' }}</view>
      <view class="ui-help">{{ selected.summary || '暂无公开说明' }}</view>
    </UiSheet>
  </view>
</template>
<script setup>
import { ref } from 'vue'
import UiSheet from '@/components/UiSheet.vue'
import { cash } from '@/utils/workbench'
const props = defineProps({ rows:Array, group:Boolean, masked:Boolean })
const selected = ref(null)
const types = { REIMBURSEMENT:'报销', ADVANCE:'备用金', SETTLEMENT:'核销', INCOME:'收入' }
const type = row => types[row.entry_type] || row.entry_type || (row.direction === 'INCOME' ? '收入' : '支出')
const amount = row => props.masked ? '••••••' : (row.direction === 'INCOME' ? '+' : '−') + cash(row.amount)
</script>
<style scoped>
.incoming {color:var(--success)}
.movement {border-bottom:1px solid var(--line)}
.movement .ui-grow {display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:3;overflow:hidden}
</style>
