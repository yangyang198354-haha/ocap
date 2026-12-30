<template>
  <div class="maple-id">
    <div class="id-row">
      红枫号 <strong>{{ profile.maple_id }}</strong>
      <button @click="copy">复制</button>
      <button v-if="!locked" @click="editing=true">修改</button>
    </div>
    <small v-if="locked">{{ profile.maple_edit_after.slice(0,10) }} 起可再次修改</small>
    <InfoSheet v-if="editing" title="修改红枫号" @dismiss="close">
      <template v-if="!profile.phone">
        <p>未绑定手机号，请在微信小程序验证身份后修改，或先绑定手机号。</p>
        <router-link to="/me/phone">绑定手机号 ›</router-link>
      </template>
      <form v-else @submit.prevent="submit">
        <template v-if="!confirming">
          <el-input v-model="input" aria-label="新红枫号" maxlength="20" placeholder="输入新红枫号" />
          <p>6～20 位，字母开头，可用字母、数字、下划线和短横线。自动转为小写，修改后 180 天内不能再次修改。</p>
          <p role="status">{{ status }}</p>
          <div class="id-row">
            <el-input v-model="code" aria-label="短信验证码" inputmode="numeric" maxlength="6" placeholder="短信验证码" autocomplete="one-time-code" />
            <button type="button" :disabled="!available || sending || seconds>0" @click="send">{{ seconds ? seconds+' 秒后重发' : '获取验证码' }}</button>
          </div>
        </template>
        <p v-else>确认修改为 {{ value }}？原红枫号将失效，180 天内不能再次修改。</p>
        <p v-if="issue" role="alert">{{ issue }}</p>
        <div class="id-row">
          <button type="button" :disabled="saving" @click="confirming ? confirming=false : close()">取消</button>
          <button type="submit" :disabled="!available || saving || !/^\d{6}$/.test(code)">{{ saving ? '保存中…' : confirming ? '确认修改' : '下一步' }}</button>
        </div>
      </form>
    </InfoSheet>
  </div>
</template>
<script setup>
import { ref, computed, watch, onBeforeUnmount } from 'vue'
import { ElMessage } from 'element-plus'
import { meApi } from '@/shared/api'
import { errorText } from '@/shared/format'
import InfoSheet from '../parts/InfoSheet.vue'

const props = defineProps({ profile:Object })
const emit = defineEmits(['saved'])
const locked = computed(() => Date.parse(props.profile.maple_edit_after) > Date.now())
const editing = ref(false), confirming = ref(false), saving = ref(false), sending = ref(false)
const input = ref(''), code = ref(''), status = ref(''), issue = ref('')
const value = computed(() => input.value.trim().toLowerCase())
const available = ref(false), seconds = ref(0)
let countdown
onBeforeUnmount(() => clearInterval(countdown))
async function copy() {
  try {
    await navigator.clipboard.writeText(props.profile.maple_id)
    ElMessage.success('红枫号已复制')
  } catch { ElMessage.info('请长按红枫号复制') }
}
function close() {
  if (saving.value) return
  editing.value = confirming.value = false
  input.value = code.value = issue.value = ''
}
watch(value, (id, _, cleanup) => {
  available.value = false
  issue.value = status.value = ''
  if (!id) return
  if (!/^[a-z][a-z0-9_-]{5,19}$/.test(id)) { status.value = '请检查红枫号格式'; return }
  let active = true
  const timer = setTimeout(async () => {
    try {
      const result = await meApi.checkMapleId(id)
      if (!active) return
      available.value = result.available
      status.value = result.available ? '可以使用' : '此红枫号不可用'
    } catch (e) { if (active) status.value = errorText(e) }
  }, 350)
  cleanup(() => { active = false; clearTimeout(timer) })
})
async function send() {
  if (sending.value || seconds.value || !available.value) return
  issue.value = ''
  sending.value = true
  try {
    await meApi.sendCode('MAPLE_CHANGE')
    seconds.value = 60
    countdown = setInterval(() => { if (--seconds.value <= 0) clearInterval(countdown) },1000)
  } catch (e) { issue.value = errorText(e) }
  finally { sending.value = false }
}
async function submit() {
  if (locked.value || saving.value || !available.value || !/^\d{6}$/.test(code.value)) return
  if (!confirming.value) { confirming.value = true; return }
  saving.value = true
  try {
    const updated = await meApi.updateMapleId(value.value,code.value)
    emit('saved',updated)
    editing.value = false
    code.value = ''
    ElMessage.success('红枫号已修改')
  } catch (e) { issue.value = errorText(e); confirming.value = false }
  finally { saving.value = false }
}
</script>
<style scoped>
.maple-id { margin:0 16px; font-size:13px; color:var(--muted) }
.id-row { display:flex; align-items:center; gap:9px; min-height:44px }
.id-row strong { flex:1; min-width:0; color:var(--text); overflow-wrap:anywhere; user-select:all }
.maple-id .id-row button,.maple-id a { font:inherit; border:0; background:none; cursor:pointer; color:var(--accent-text); flex:none; padding:0 3px; min-height:44px }
.id-row button:disabled { opacity:.5 }
small { display:block; padding-bottom:8px }
</style>
