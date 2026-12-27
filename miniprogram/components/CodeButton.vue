<template>
  <button class="wb-button small" :class="{ 'guide-code': inline, 'guide-muted': inline && (disabled || sending || left>0) }" :disabled="disabled || sending || left>0" @click="send">
    {{ sending ? '发送中…' : left ? left+' 秒后重发' : label }}
  </button>
</template>
<script setup>
import { onUnmounted,ref } from 'vue'
import { api } from '@/utils/api'
import { showSmsCodeSent } from '@/utils/sms'
import { toast } from '@/utils/workbench'
const props=defineProps({purpose:String,label:String,target:String,disabled:Boolean,inline:Boolean})
const emit=defineEmits(['error','sent'])
const left=ref(0),sending=ref(false)
let timer,disposed=false
function fail(message) { emit('error',message); toast(message) }
async function send() {
  if (sending.value || left.value || props.disabled) return
  const email=props.purpose==='EMAIL_VERIFY'
  if (!email && props.purpose!=='MAPLE_CHANGE' && !/^\d{11}$/.test(props.target)) return fail('请输入 11 位手机号')
  sending.value=true
  emit('error','')
  try {
    const target=props.target
    const data=await api.sendMeCode(props.purpose,email || props.purpose==='CANCEL' ? undefined : target)
    if (disposed) return
    left.value=Number(data?.resend_after)||60
    emit('sent',target)
    timer=setInterval(()=>{if (--left.value<=0) clearInterval(timer)},1000)
    if (email) toast('验证码已发送，请查看邮箱')
    else showSmsCodeSent()
  } catch(e) { fail(e.message || '验证码发送失败，请重试') }
  finally { sending.value=false }
}
onUnmounted(()=>{ disposed=true; clearInterval(timer) })
</script>
<style scoped>
.guide-code { padding:0 4px; background:transparent; color:var(--accent-text); font-size:13px; line-height:44px; font-weight:600; }
.guide-code::after { border:0 }
.guide-muted { opacity:.55; color:var(--muted); background:transparent }
</style>
