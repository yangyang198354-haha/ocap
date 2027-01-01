<template>
  <button v-if="owners.length" class="invite-trigger" type="button" @click="open">{{ label }}</button>
  <el-dialog v-model="visible" append-to-body class="invite-dialog" :width="kind ? '740px':'428px'"
    :title="!kind?'邀请加入':resident?'邀请同住人':'邀请其他业主'" align-center @close="reset">
    <div v-if="!kind" class="invite-options">
      <button v-for="item in options" :key="item.kind" @click="generate(item.kind)">
        <PersonalIcon :name="item.icon"/><span><b>{{ item.label }}</b>{{ item.note }}</span>›
      </button>
    </div>
    <div v-else class="invite-grid">
      <div class="ticket">
        <a v-if="card?.poster" :href="card.poster" target="_blank" rel="noopener" aria-label="预览邀请海报">
          <img :src="card.poster" alt="赛博红枫邀请卡"/>
        </a>
        <img v-else class="placeholder" :src="inviteCover(theme.current, kind)" alt=""/>
        <div>{{ card ? '扫码打开邀请' : busy ? '正在生成邀请…' : failure || '暂未生成邀请' }}</div>
        <small v-if="card">{{ resident ? '仅限一人 · ' + new Date(card.expires_at).toLocaleString('zh-CN',{hour12:false,month:'long',day:'numeric',hour:'2-digit',minute:'2-digit'}) + ' 前有效' : '长期有效 · 可分享给多位业主' }}</small>
      </div>
      <div class="invite-options">
        <label v-if="resident">邀请关联房屋
          <el-select v-model="selected" :disabled="busy" @change="generate('resident')">
            <el-option v-for="u in owners" :key="u.unit_id" :value="u.unit_id" :label="u.specific_part"/>
          </el-select>
        </label>
        <strong>{{ resident?'把邀请发给同住人':'邀请邻居加入赛博红枫' }}</strong>
        <p>{{ resident?'请单独发送给家人或同住人员。房号仅登录后可见，提交后仍需产权业主确认。':'可分享至业主群。每位业主登录后，需自行关联名下房屋。' }}</p>
        <template v-if="card">
          <el-button type="primary" size="large" @click="copy">复制邀请链接</el-button>
          <a :href="card.poster" :download="card.poster.startsWith('data:image/jpeg') ? '赛博红枫邀请.jpg' : '赛博红枫邀请.png'" target="_blank" rel="noopener">保存邀请海报</a>
          <button v-if="resident" class="revoke" :disabled="busy" @click="revoke">撤销邀请</button>
        </template>
        <el-button v-else :loading="busy" @click="generate(kind)">重新生成</el-button>
        <button class="back" :disabled="busy" @click="reset">返回选择</button>
      </div>
    </div>
  </el-dialog>
</template>
<script setup>
import PersonalIcon from '@/portal/parts/PersonalIcon.vue'
import { computed,ref,watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
import { unitApi } from '@/shared/api'
import { useThemeStore } from '@/theme/store'
import { inviteCover } from './inviteCover'

const props=defineProps({unitId:Number,label:{type:String,default:'邀请加入'}})
const failure=ref('')
const auth=useAuthStore()
const theme=useThemeStore()
const owners=computed(()=>auth.ownerUnits || [])
const options=[
  {kind:'owner',icon:'home',label:'邀请其他业主',note:'分享给邻居，由对方自行关联房屋'},
  {kind:'resident',icon:'people',label:'邀请同住人',note:'邀请家人或同住人员，申请后由您确认'}
]
const visible=ref(false), kind=ref(''), selected=ref(), card=ref(), busy=ref(false)
const resident=computed(()=>kind.value==='resident')
let version=0
watch(()=>theme.current,()=>{
  if(visible.value && kind.value) generate(kind.value)
})
function reset(){
  version++
  card.value=null
  kind.value=''
  busy.value=false
}
function open(){
  selected.value=props.unitId || owners.value[0].unit_id
  visible.value=true
  if(props.unitId) generate('resident')
}
async function generate(type){
  const current=++version
  busy.value=true
  failure.value=''
  kind.value=type
  card.value=null
  try {
    const data=await unitApi.invite(type,resident.value?selected.value:undefined,theme.current)
    if(current===version)card.value=data
  } catch(e){if(current===version) failure.value=e.message || '邀请生成失败，请重试'}
  finally{if(current===version)busy.value=false}
}
async function copy(){
  const url=card.value.url
  try{await navigator.clipboard.writeText(url); ElMessage.success('邀请链接已复制')}
  catch{window.prompt('请复制邀请链接',url)}
}
async function revoke(){
  const token=card.value.token
  try{
    await ElMessageBox.confirm('撤销后，已分享的链接和海报将失效。','撤销邀请？')
    busy.value=true
    await unitApi.revokeInvite(token)
    visible.value=false
    ElMessage.success('邀请已撤销')
  }catch(e){if(e?.message)ElMessage.error(e.message)}
  finally{busy.value=false}
}
</script>
<style scoped>
.invite-trigger,.back,.revoke{font:inherit;color:var(--accent-text);cursor:pointer;border:none;background:none;padding:5px 8px;font-weight:600}
:global(.el-dialog.invite-dialog){max-width:94vw;border-radius:24px;padding:26px;max-height:92dvh;overflow:auto}
.invite-options,.invite-options span{display:flex;flex-direction:column;gap:14px;min-width:0;justify-content:center}
.invite-options span{flex:1;gap:6px}.invite-options b,.invite-options strong{font-size:17px;color:var(--el-text-color-primary)}
.invite-options>button:not(.el-button,.back,.revoke){display:flex;align-items:center;text-align:left;gap:16px;background:var(--el-fill-color-light);border:1px solid var(--el-border-color);border-radius:16px;padding:18px 14px;cursor:pointer;color:inherit}
.invite-options>button:hover{border-color:var(--el-color-primary)!important}
.invite-options .personal-icon{color:var(--el-color-primary);width:32px;height:32px}
.invite-grid{display:grid;grid-template-columns:46% 1fr;gap:24px}
.ticket{overflow:hidden;text-align:center;align-self:center;background:var(--surface);color:var(--text);border-radius:20px;box-shadow:var(--shadow);padding-bottom:14px;line-height:1.9}
.ticket img{width:100%;display:block}.ticket small{color:var(--muted)}
.invite-options p{margin:0;line-height:1.7}.invite-options a{text-align:center;color:var(--el-color-primary);padding:10px;border:1px solid;border-radius:12px}
.invite-options .el-select{margin-top:7px}.invite-options .revoke{color:var(--el-color-danger)}
@media(max-width:767.98px){
.ticket img.placeholder{display:none}
:global(.el-dialog.invite-dialog){margin:auto auto 0!important;max-width:100%;width:100%!important;border-radius:25px 25px 0 0;padding:20px 20px calc(22px + env(safe-area-inset-bottom))}
.invite-options label{min-width:0;max-width:100%}.invite-options .el-select{width:100%}
.invite-options .revoke,.invite-options .back{min-height:44px}
.invite-grid{display:flex;flex-direction:column;gap:14px}.ticket{width:min(100%,300px,38dvh)}.invite-grid .invite-options{display:contents}.invite-options label{order:-1}.invite-options{gap:10px}.invite-options strong{display:none}.invite-options p{font-size:13px}
}
</style>
