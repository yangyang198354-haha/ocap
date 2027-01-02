<template>
  <ThemeRoot :hide-tabs="true">
    <view class="invitation">
      <template v-if="token">
        <image class="letter" :src="'/pages/invite/static/'+theme.current+'-welcome.jpg'" mode="widthFix"/>
        <view class="heading">{{ info?.unit_id?'您收到一份同住邀请':'欢迎加入赛博红枫' }}</view>
        <view class="card stack">
          <template v-if="!logged">
            <button class="btn" @click="login">微信登录或注册</button>
          </template>
          <template v-else-if="error">
            <view>{{ error }}</view><button class="btn" @click="resolve">重新查看邀请</button>
          </template>
          <template v-else-if="info?.status">
            <view class="title">{{ statuses[info.status] || '申请已处理' }}</view>
            <button class="btn" @click="goHousing(info.status==='LINKED'?'list':'records')">查看详情</button>
          </template>
          <template v-else-if="info?.unit_id">
            <view class="title">{{ info.specific_part }}</view>
            <label>真实姓名<input v-model="name" maxlength="64" placeholder="请输入您的真实姓名"/></label>
            <button class="btn" :disabled="busy" @click="apply">申请成为同住人</button>
            <view class="muted">提交后，需等待产权业主确认</view>
          </template>
          <template v-else-if="info?.kind==='owner'">
            <view>登录后可查阅开放资料。关联房屋后，可按身份参与相关事项。</view>
            <button class="btn" @click="goHousing('auth')">申请关联房屋</button>
          </template>
          <view v-else>正在查看邀请…</view>
        </view>
        <view v-if="logged && info?.kind!=='owner'" class="link" @click="goHousing('auth')">我是产权业主，去关联房屋 ›</view>
        <navigator v-if="logged" class="link" open-type="reLaunch" url="/pages/index/index">进入首页</navigator>
      </template>
      <template v-else>
        <picker v-if="resident && units.length" :range="units" range-key="specific_part" :value="index" :disabled="busy" @change="pick">
          <view class="card address"><view><view class="muted">邀请关联房屋</view><view class="title">{{ units[index].specific_part }}</view></view>⌄</view>
        </picker>
        <view v-if="card" class="stack">
          <view class="card ticket">
            <image mode="widthFix" :src="card.poster" @click="preview"/>
            <view>扫码打开邀请</view>
            <view class="muted">{{ resident?'仅限一人 · '+expiry+' 前有效':'长期有效 · 可分享给多位业主' }}</view>
          </view>
          <button class="btn" open-type="share">分享给微信好友</button>
          <view class="actions">
            <button class="btn btn--secondary" @click="save">保存邀请海报</button>
            <button class="btn btn--secondary" @click="copy">复制链接</button>
          </view>
          <view class="muted">{{ resident?'请单独发送，申请后仍需产权业主确认':'请每位业主自行申请关联房屋' }}</view>
          <view v-if="resident" class="link" @click="revoke">撤销邀请</view>
        </view>
        <view v-else class="card stack">
          <view>{{ busy?'正在生成邀请…':error }}</view>
          <button v-if="!busy" class="btn" @click="prepare">重新生成</button>
        </view>
      </template>
    </view>
  </ThemeRoot>
</template>
<script setup>
import { copyText, showFailure } from '@/utils/permissions'
import { temporaryPath, releaseFile, finishWrite } from '@/utils/localFiles'
import { computed,onBeforeUnmount,ref,watch } from 'vue'
import { useThemeStore } from '@/store/theme'
import { onLoad,onShow,onShareAppMessage } from '@dcloudio/uni-app'
import ThemeRoot from '@/components/ThemeRoot.vue'
import { api,getToken } from '@/utils/api'
import { goHousing,isOwner } from '@/utils/menu'

const theme=useThemeStore()
const token=ref(''),logged=ref(false),info=ref(),name=ref(''),busy=ref(false),error=ref('')
const units=ref([]),index=ref(0),resident=ref(false),card=ref()
const statuses={LINKED:'您已关联该房屋',PENDING:'申请已提交，等待产权业主确认',APPROVED:'同住申请已通过',REJECTED:'申请未通过',WITHDRAWN:'申请已撤回'}
const expiry=computed(()=>new Date(card.value?.expires_at).toLocaleString())
const toast=title=>uni.showToast({title,icon:'none'})
let requested=0
let previewPath = ''
let disposed = false
function clearPreview() {
  releaseFile(previewPath)
  previewPath = ''
}
onBeforeUnmount(() => { disposed = true; clearPreview() })
watch(card, clearPreview)
onLoad(q=>{
  uni.hideShareMenu({menus:['shareAppMessage','shareTimeline']})
  token.value=q?.invite || q?.scene || ''
  requested=Number(q?.unit)
  resident.value=!!requested || q?.kind==='resident'
  uni.setNavigationBarTitle({title:token.value?'赛博红枫':resident.value?'邀请同住人':'邀请其他业主'})
  if(!token.value)prepare()
})
onShow(()=>{
  clearPreview()
  if(!token.value)return
  logged.value=!!getToken()
  if(logged.value)resolve()
})
watch(()=>theme.current,()=>{
  if(card.value && !token.value)prepare()
})
async function prepare(){
  if(busy.value)return
  busy.value=true
  error.value=''
  card.value=null
  try{
    if(resident.value && !units.value.length){
      const housing=await api.housing()
      units.value= housing.units.filter(isOwner)
      if(!units.value.length)throw Error('暂无可邀请的房屋')
      if(requested){
        const i=units.value.findIndex(u=>u.unit_id===requested)
        if(i<0){units.value=[];throw Error('该房屋已不在您的关联列表中')}
        index.value=i
      }
    }
    const coverTheme=theme.current
    const data=await api.invite(resident.value?'resident':'owner',units.value[index.value]?.unit_id,coverTheme)
    card.value={...data,coverTheme}
  }catch(e){error.value=e.message}
  finally{
    busy.value=false
    if(card.value && card.value.coverTheme!==theme.current)prepare()
  }
}
function pick(e){
  index.value=Number(e.detail.value)
  prepare()
}
onShareAppMessage(()=>{
  if(!card.value)return {title:'赛博红枫',path:'/pages/index/index',imageUrl:'/static/app-icon.png'}
  return {title:resident.value?'赛博红枫 · 您收到一份同住邀请':'欢迎加入赛博红枫',
    path:'/pages/invite/index?invite='+card.value.token,
    imageUrl:'/pages/invite/static/'+card.value.coverTheme+(resident.value?'-resident.jpg':'-owner.jpg')}
})
function copy(){ copyText(card.value?.url) }
function revoke(){
  if(busy.value)return
  uni.showModal({title:'撤销邀请？',content:'已分享的链接和海报将失效。',async success(res){
    if(!res.confirm)return
    busy.value=true
    try{
      await api.revokeInvite(card.value.token)
      card.value=null
      error.value='邀请已撤销'
    }catch(e){toast(e.message)}
    finally{busy.value=false}
  }})
}
function withPoster(next) {
  const current = card.value
  const owner = getToken()
  const match = /^data:image\/(jpeg|png);base64,(.+)$/.exec(current?.poster || '')
  if (!match) return toast('海报无效，请重新生成')
  let filePath
  const fail = () => { releaseFile(filePath); toast('生成海报失败，请检查可用空间') }
  try {
    filePath = temporaryPath('poster', match[1] === 'jpeg' ? 'jpg' : 'png')
    uni.getFileSystemManager().writeFile({
      filePath, data: match[2], encoding: 'base64', fail,
      success() {
        if (!finishWrite(filePath)) return
        if (disposed || current !== card.value || owner !== getToken()) return releaseFile(filePath)
        try { next(filePath) } catch { fail() }
      }
    })
  } catch { fail() }
}
function preview() {
  withPoster(path => {
    clearPreview()
    previewPath = path
    uni.previewImage({ urls: [path], fail: () => { releaseFile(path); toast('无法预览海报，请重试') } })
  })
}
function save() {
  if (typeof uni.saveImageToPhotosAlbum !== 'function') return toast('当前环境不支持保存，请长按海报')
  withPoster(filePath => uni.saveImageToPhotosAlbum({
    filePath, success: () => toast('已保存到相册'),
    fail: error => showFailure(error, 'save', '保存失败，请检查空间或长按海报保存'),
    complete: () => releaseFile(filePath)
  }))
}
function login(){
  if(!/^[a-f0-9]{32}$/.test(token.value))return toast('邀请链接不正确')
  uni.navigateTo({url:'/pages/login/index?invite='+token.value})
}
async function resolve(){
  error.value=''
  try{info.value=await api.resolveInvite(token.value)}
  catch(e){error.value=e.message}
}
async function apply(){
  if(busy.value)return
  if(!name.value.trim())return toast('请填写真实姓名')
  busy.value=true
  try{
    await api.createResidentApplication({unit_id:info.value.unit_id,applicant_name:name.value.trim(),invite_token:token.value})
  }catch(e){toast(e.message)}
  finally{await resolve();busy.value=false}
}
</script>
<style scoped>
.invitation{padding:20rpx 34rpx 70rpx;text-align:center;min-height:100vh;background:linear-gradient(150deg,var(--surface-tint),var(--glass) 55%,transparent)}
.stack{display:flex;flex-direction:column;gap:26rpx}
.invitation .card{margin:18rpx 0;padding:36rpx}
.invitation .ticket{padding:0 0 24rpx;overflow:hidden;background:var(--surface);color:var(--text)}
.ticket image{display:block;width:100%}.ticket .muted{color:var(--muted);border-top:1px dashed var(--line);margin-top:22rpx;padding-top:20rpx}
.address,.actions{display:flex;gap:20rpx;align-items:center;justify-content:space-between;text-align:left}
.actions button{flex:1}.invitation .btn{width:100%;margin:0;border-radius:28rpx}
.invitation .link{margin:18rpx 0}.letter{width:100%;border-radius:32rpx;margin:45rpx 0 24rpx}
.heading{font-size:44rpx;font-weight:700;margin-bottom:40rpx}
label{text-align:left}input{margin-top:16rpx;border-radius:22rpx;border:1px solid var(--line);padding:20rpx}
</style>
