<template>
  <div v-if="!editing">
    <button class="account-row" @click="editing=true">重新生成报表 ›</button>
    <router-link class="account-row" to="/historical-expenses">历史支出导入 ›</router-link>
  </div>
  <form v-else @submit.prevent="submit">
    <template v-if="!confirming">
      <div class="segments">
        <button type="button" :aria-pressed="!annual" @click="annual=false">季度</button>
        <button type="button" :aria-pressed="annual" @click="annual=true">年度</button>
      </div>
      <div class="pair">
        <select v-model="year" aria-label="报表年份">
          <option v-for="i in current-1999" :key="i" :value="current-i+1">{{ current-i+1 }} 年</option>
        </select>
        <select v-if="!annual" v-model="quarter" aria-label="报表季度">
          <option v-for="i in 4" :key="i" :value="i">第 {{ i }} 季度</option>
        </select>
      </div>
    </template>
    <strong v-else>{{ periodLabel(params) }}</strong>
    <p>按全部账户重新汇总已结束的周期，更新报表，保留原始流水。</p>
    <p v-if="error" role="alert">{{ error }}</p>
    <button :disabled="busy">{{ busy ? '正在生成…' : confirming ? '确认生成' : '下一步' }}</button>
  </form>
</template>
<script setup>
import { ref, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { ledgerApi } from '@/shared/api'
import { periodLabel } from './financeMobile'
const props = defineProps({ current:Number })
const emit = defineEmits(['generated'])
const editing = ref(false)
const confirming = ref(false)
const busy = ref(false)
const annual = ref(false)
const year = ref(props.current)
const quarter = ref(1)
const error = ref('')
const params = computed(() => annual.value ? { period_type:'YEAR', year:year.value } :
  { period_type:'QUARTER', year:year.value, quarter:quarter.value })
async function submit() {
  if (busy.value) return
  error.value = ''
  if (new Date(year.value,annual.value ? 12 : quarter.value*3,1) > new Date()) {
    error.value = '请选择已结束的周期'
    return
  }
  if (!confirming.value) { confirming.value = true; return }
  busy.value = true
  try {
    await ledgerApi.generate(params.value)
    ElMessage.success('报表已生成')
    emit('generated')
  } catch (e) { error.value = e.message || '生成失败，请重试' }
  finally { busy.value = false }
}
</script>
