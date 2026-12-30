<template>
  <el-dialog v-model="visible" class="work-dialog" :fullscreen="mobile" :title="mobile?'2 核对数据':'导入预检'" width="min(780px,94vw)" :close-on-click-modal="false">
    <div v-if="preview" class="personal-stack">
      <b>{{ source.name }} · 有效 {{ preview.valid_count }} 笔 · 合计 ¥{{ preview.total_amount }}</b>
      <span>重复 {{ preview.duplicate_count }} 行　错误 {{ preview.error_count }} 行</span>
      <section v-if="preview.unmatched?.length">
        <p>请为未匹配的类型选择对应项，同名行将一并调整。</p>
        <div class="row" v-for="(name,index) in preview.unmatched" :key="name">
          <span>{{ name || '空白类型' }}</span>
          <el-select v-model="choices[index]" filterable placeholder="请选择类型" style="width:260px">
            <el-option v-for="c in categories" :key="c" :label="c" :value="c" />
          </el-select>
        </div>
      </section>
      <p v-if="categoryError">{{ categoryError }} <el-button @click="refreshCategories">重试</el-button></p>
      <div v-if="preview.errors.length" class="issues">
        <div v-for="issue in preview.errors" :key="issue.row">第 {{ issue.row }} 行 · {{ issue.detail }}</div>
      </div>
      <small class="muted">预览最多显示前 100 笔和前 100 条异常。重复及其他无效行会跳过。</small>
      <WorkLines v-if="mobile" :key="preview.preview_id" :rows="preview.records || []" />
      <el-table v-else :data="preview.records" max-height="300">
        <el-table-column prop="occurred_on" label="日期" width="125" />
        <el-table-column prop="category" label="类型" />
        <el-table-column :prop="expense?'purpose':'source_note'" label="来源 / 用途事由" />
        <el-table-column prop="amount" label="金额" align="right" />
      </el-table>
    </div>
    <template #footer>
      <el-button @click="visible=false">取消</el-button>
      <el-button v-if="preview?.unmatched?.length" type="primary" :loading="busy" @click="rematch">重新预检</el-button>
      <el-button v-else type="primary" :disabled="!preview?.valid_count" @click="confirm">{{ expense?'提交审批':'保存有效记录为草稿' }}</el-button>
    </template>
  </el-dialog>
</template>
<script setup>
import { ref,inject } from 'vue'
import WorkLines from './WorkLines.vue'
const mobile=inject('mobileWork',ref(false))
import { ElMessage } from 'element-plus'
import { historicalExpenseApi, incomeApi } from '@/shared/api'
import { errorText } from '@/shared/format'
import { useCategories } from './useCategories'
const props = defineProps({ expense:Boolean })
const emit = defineEmits(['confirm'])
const { categories,categoryError,refreshCategories } = useCategories(props.expense?'EXPENSE':'INCOME')
const visible=ref(false), busy=ref(false), preview=ref(null), choices=ref([])
let source, account, flow, mapping
async function inspect() {
  busy.value=true
  try {
    preview.value=await (props.expense?historicalExpenseApi:incomeApi).preview(source,account,{mapping})
    choices.value=[]
    visible.value=true
  } catch(e) { ElMessage.error(errorText(e)) }
  finally { busy.value=false }
}
function rematch() {
  const entries=preview.value.unmatched.map((name,i)=>[name,choices.value[i]])
  if(entries.some(([,v])=>!v)) return ElMessage.warning('请先匹配全部类型')
  mapping={...mapping,...Object.fromEntries(entries)}
  return inspect()
}
function open(file,accountId,flowId) {
  if(busy.value) return
  source=file; account=accountId; flow=flowId; mapping={}
  return inspect()
}
function confirm() {
  if(!visible.value || busy.value) return
  visible.value=false
  emit('confirm', source, {accountId:account,flowId:flow,previewId:preview.value.preview_id,mapping})
}
defineExpose({open})
</script>
<style scoped>
.issues { max-height:140px; overflow:auto; color:var(--warning) }
</style>
