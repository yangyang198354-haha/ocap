<template>
  <main class="join">
    <section>
      <img :src="inviteCover(theme.current, 'welcome')" alt="赛博红枫">
      <h1>{{ info?.unit_id?'您收到一份同住邀请':'欢迎加入赛博红枫' }}</h1>
      <div class="join-panel">
        <template v-if="!logged">
          <p>登录后查看邀请，认证产权或申请成为同住人。</p>
          <el-button type="primary" @click="router.push({path:'/login',query:{redirect:route.fullPath}})">登录或注册</el-button>
        </template>
        <template v-else-if="error">
          <p role="alert">{{ error }}</p>
          <el-button @click="resolve">重新查看邀请</el-button>
        </template>
        <template v-else-if="info?.status">
          <h2>{{ statuses[info.status] || '申请已处理' }}</h2>
          <el-button type="primary" @click="router.push(info.status==='LINKED'?'/units':'/units/applications?tab=records')">查看详情</el-button>
        </template>
        <form v-else-if="info?.unit_id" @submit.prevent="apply">
          <strong>{{ info.specific_part }}</strong>
          <label>真实姓名<el-input v-model="name" maxlength="64" placeholder="请输入您的真实姓名"/></label>
          <el-button native-type="submit" type="primary" :loading="busy">申请成为同住人</el-button>
          <small>提交后，需等待产权业主确认</small>
        </form>
        <template v-else-if="info?.kind==='owner'">
          <p>认证名下房屋后，即可查看公共收支、参与社区事务。</p>
          <el-button type="primary" @click="certify">开始业主认证</el-button>
        </template>
        <p v-else>正在查看邀请…</p>
      </div>
      <button v-if="logged && info?.kind!=='owner'" @click="certify">我是产权业主，去认证 ›</button>
      <router-link v-if="logged" to="/">进入首页</router-link>
    </section>
  </main>
</template>
<script setup>
import { ref, watch } from 'vue'
import { useRoute,useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { getToken } from '@/shared/http'
import { unitApi } from '@/shared/api'
import { useThemeStore } from '@/theme/store'
import { inviteCover } from './inviteCover'
const theme=useThemeStore()
const route=useRoute(),router=useRouter()
const logged=!!getToken(),info=ref(),name=ref(''),busy=ref(false),error=ref('')
const statuses={LINKED:'您已关联该房屋',PENDING:'申请已提交，等待产权业主确认',APPROVED:'同住申请已通过',REJECTED:'申请未通过',WITHDRAWN:'申请已撤回'}
const certify=()=>router.push('/units/pick?guide=owner')
async function resolve(){
  if(!logged)return
  const hash=route.hash
  error.value=''
  info.value=null
  try{
    const data=await unitApi.resolveInvite(hash.slice(1))
    if(route.hash===hash)info.value=data
  }catch(e){if(route.hash===hash)error.value=e.message}
}
watch(()=>route.hash,()=>{name.value='';resolve()},{immediate:true})
async function apply(){
  if(busy.value)return
  if(!name.value.trim())return ElMessage.warning('请填写真实姓名')
  busy.value=true
  try{
    await unitApi.createResidentApplication({unit_id:info.value.unit_id,applicant_name:name.value.trim(),invite_token:route.hash.slice(1)})
    await resolve()
  }catch(e){ElMessage.error(e.message);await resolve()}
  finally{busy.value=false}
}
</script>
<style scoped>
.join{min-height:100dvh;background:radial-gradient(ellipse at 75% 15%,color-mix(in srgb,var(--accent) 12%,transparent),transparent 45%),var(--bg);color:var(--text);display:grid;place-items:center;padding:24px 18px;box-sizing:border-box}
section{overflow-wrap:anywhere;text-align:center;width:min(100%,420px);min-width:0}
img{width:100%;aspect-ratio:340/190;border-radius:18px}h1{font-size:24px;margin:12px 0 23px}h2{font-size:19px}
.join-panel,form{display:flex;flex-direction:column;gap:20px}.join-panel{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius-md);padding:26px;box-shadow:var(--shadow)}
label,strong{text-align:left;font-size:16px}.el-input{margin-top:9px}.el-button,.el-input{height:46px;border-radius:14px}
p,small{color:var(--muted);line-height:1.7;margin:0}button:not(.el-button),a{display:block;color:var(--accent-text);cursor:pointer;background:none;border:0;margin:20px auto;font-size:14px}
@media(max-width:600px){.join{align-items:start;padding-top:8vh}.join-panel{padding:20px}}
</style>
