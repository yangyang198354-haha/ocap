<template>
  <div class="row">
    <el-button link type="primary" @click="open('')">查看申请</el-button>
    <el-button @click="open('REJECT')">拒绝</el-button>
    <el-button type="primary" @click="open('APPROVE')">同意</el-button>
    <el-drawer v-model="visible" append-to-body size="min(94vw,460px)" :title="decision ? '确认处理同住申请' : '同住申请详情'">
      <div class="personal-stack">
        <h2>{{ item.unit?.specific_part }}</h2>
        <p>申请人　<router-link v-if="item.applicant?.id" :to="'/users/'+item.applicant.id+'/profile'">{{ item.applicant.nickname || item.applicant.account_no }}</router-link></p>
        <p>实名　{{ item.applicant_name || '未填写' }}</p>
        <p>申请时间　{{ formatDateTime(item.created_at) }}</p>
        <div v-if="!decision" class="row">
          <el-button @click="decision='REJECT'">拒绝</el-button>
          <el-button type="primary" @click="decision='APPROVE'">同意</el-button>
        </div>
        <template v-else>
          <p>{{ decision==='APPROVE' ? '同意后，对方将成为该房屋的同住人。' : '拒绝后，此申请将结束。' }}</p>
          <div class="row">
            <el-button :disabled="busy" @click="decision=''">返回</el-button>
            <el-button :loading="busy" :type="decision==='APPROVE'?'primary':'danger'" @click="submit">
              {{ decision==='APPROVE'?'确认同意':'确认拒绝' }}
            </el-button>
          </div>
        </template>
      </div>
    </el-drawer>
  </div>
</template>
<script setup>
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { useHousingStore } from '@/stores/housing'
import { unitApi } from '@/shared/api'
import { formatDateTime, errorText } from '@/shared/format'
const props = defineProps({ item:Object })
const emit = defineEmits(['updated'])
const store = useHousingStore()
const visible = ref(false)
const busy = ref(false)
const decision = ref('')
function open(value) {
  if (busy.value) return
  decision.value = value
  visible.value = true
}
async function submit() {
  if (busy.value || !decision.value) return
  busy.value = true
  try {
    await unitApi.decideResidentApplication(props.item.id,decision.value)
    visible.value = false
    ElMessage.success('已处理')
    emit('updated')
    await store.refresh().catch(() => ElMessage.warning('已处理，请刷新查看最新记录'))
  } catch (e) { ElMessage.error(errorText(e)) }
  finally { busy.value = false }
}
</script>
