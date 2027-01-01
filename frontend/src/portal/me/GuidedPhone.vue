<template>
  <section class="card stage">
    <template v-if="!complete">
      <el-button link :disabled="busy" @click="emit('back')">‹ 返回完善资料</el-button>
      <h1>绑定手机号</h1>
      <p>绑定手机号后，可更方便地关联房屋。也可以用手机号和验证码登录。</p>
      <form @submit.prevent="bind">
        <el-input v-model="phone" :disabled="busy" @input="code=''; issue=''" type="tel" autocomplete="tel" placeholder="手机号" maxlength="11" aria-label="手机号码">
          <template #prepend>+86</template>
        </el-input>
        <div class="code-row">
          <el-input v-model="code" :disabled="busy" maxlength="6" inputmode="numeric" autocomplete="one-time-code" placeholder="6 位验证码" aria-label="短信验证码" />
          <el-button :disabled="busy || !valid || left>0" @click="send">{{ left ? left+'s 后重发':'获取验证码' }}</el-button>
        </div>
        <el-button type="primary" native-type="submit" :disabled="busy || !valid || !/^\d{6}$/.test(code)">绑定并继续</el-button>
      </form>
      <el-button :disabled="busy" @click="done('欢迎加入赛博红枫','以后可以在「我的」中绑定手机号。')">稍后绑定</el-button>
    </template>
    <template v-else>
      <h1>{{ heading }}</h1><p>{{ summary }}</p>
      <template v-if="units.length">
        <el-checkbox-group v-model="selected" :disabled="busy">
          <el-checkbox v-for="unit in units" :key="unit.unit_id" :value="unit.unit_id">{{ unit.specific_part }} · {{ unit.unit_type_label }}</el-checkbox>
        </el-checkbox-group>
        <el-button type="primary" :disabled="!selected.length || busy" @click="confirmUnits">确认是我的房屋</el-button>
      </template>
      <el-button v-if="retry" :disabled="busy" @click="loadUnits">重新读取房屋</el-button>
      <el-button :disabled="busy" :type="units.length?'default':'primary'" @click="emit('finish')">{{ units.length?'暂不确认，继续':label }}</el-button>
    </template>
    <p v-if="issue" role="alert">{{ issue }}</p>
  </section>
</template>
<script setup>
import { computed, onUnmounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
import { useThemeStore } from '@/theme/store'
import { meApi } from '@/shared/api'
import { errorText } from '@/shared/format'
import { SMS_CODE_SENT } from '../../../../shared/sms.mjs'

const props=defineProps({destination:String,label:String})
const emit=defineEmits(['back','done','finish'])
const auth=useAuthStore(), theme=useThemeStore()
const phone=ref(''), code=ref(''), issue=ref(''), busy=ref(false), left=ref(0)
const valid=computed(()=>/^1[3-9]\d{9}$/.test(phone.value))
const complete=ref(false), heading=ref(''), summary=ref('')
const units=ref([]), selected=ref([]), retry=ref(false)
let timer
onUnmounted(()=>clearInterval(timer))

function done(title,message) {
  heading.value=title
  summary.value=message
  issue.value=''
  complete.value=true
  emit('done')
}
async function send() {
  if (busy.value || !valid.value || left.value) return
  busy.value=true
  issue.value=''
  try {
    const result=await meApi.sendCode('BIND_PHONE',phone.value)
    left.value=result?.resend_after || 60
    timer=setInterval(()=>{ if (--left.value<=0) clearInterval(timer) },1000)
    ElMessage.success(SMS_CODE_SENT)
  } catch(e) { issue.value=errorText(e) }
  finally { busy.value=false }
}
async function bind() {
  if (busy.value || !valid.value || !/^\d{6}$/.test(code.value)) return
  busy.value=true
  issue.value=''
  try {
    let result=await meApi.bindPhoneGuided(phone.value,code.value,false)
    if (result.requires_merge_confirmation) {
      const masked=phone.value.slice(0,3)+' **** '+phone.value.slice(-4)
      const confirmed=await ElMessageBox.confirm('手机号 '+masked+' 已注册。合并后保留手机号原账号，当前微信将关联到该账号。','确认合并账号？',{confirmButtonText:'确认合并',cancelButtonText:'取消'}).catch(()=>false)
      if (!confirmed) return
      result=await meApi.bindPhoneGuided(phone.value,code.value,true)
      if (result.requires_merge_confirmation) throw Error('账号合并未完成，请重试')
    }
    phone.value=code.value=''
    if (result.merged) {
      auth.setAuth(result.token,null)
      await theme.reconcileAfterLogin()
      done('账号已合并','已保留手机号原账号，可在「我的」中查看。')
    } else {
      done('手机号已绑定',result.registry_match?.pending?'有待确认的房屋，请前往「我的房屋」查看。':'可在「我的房屋」中申请关联。')
    }
    await auth.fetchMe().catch(()=>null)
    if (!result.merged && result.registry_match?.pending && !props.destination.startsWith('/join#')) await loadUnits()
  } catch(e) { issue.value=errorText(e) }
  finally { busy.value=false }
}
async function loadUnits() {
  busy.value=true
  retry.value=false
  try {
    const data=await meApi.registryMatches()
    units.value=data.pending ? data.units || [] : []
    selected.value=units.value.length===1 ? [units.value[0].unit_id] : []
    if (units.value.length) done('找到 '+units.value.length+' 套房屋','请核对房屋信息，仅勾选您名下的房屋。')
    else done('手机号已绑定','暂无待确认房屋，可在「我的房屋」中查看。')
  } catch {
    retry.value=true
    summary.value='暂时无法读取房屋，可重试或稍后前往「我的房屋」。'
  } finally { busy.value=false }
}
async function confirmUnits() {
  if (busy.value || !selected.value.length) return
  busy.value=true
  const names=units.value.filter(u=>selected.value.includes(u.unit_id)).map(u=>u.specific_part)
  try {
    if (!await ElMessageBox.confirm('请确认以下房屋属于您 · '+names.join('、'),'确认房屋信息',{confirmButtonText:'确认关联'}).catch(()=>false)) return
    const data=await meApi.confirmRegistryMatches(selected.value)
    units.value=[]
    done(data.failed?'房屋关联结果':'房屋关联成功','成功 '+data.succeeded+' 套'+(data.failed?'，未成功 '+data.failed+' 套':'')+'。可在「我的房屋」中查看。')
    await auth.fetchMe().catch(()=>null)
  } catch(e) { issue.value=errorText(e) }
  finally { busy.value=false }
}
</script>
<style scoped>
form { display:grid; gap:12px; grid-template-columns:minmax(0,1fr) }
.code-row { display:grid; grid-template-columns:minmax(0,1fr) auto; gap:8px }
.el-checkbox { display:flex; text-align:left; height:auto; min-height:44px; margin:0 }
.el-checkbox :deep(.el-checkbox__label) { white-space:normal; overflow-wrap:anywhere }
</style>
