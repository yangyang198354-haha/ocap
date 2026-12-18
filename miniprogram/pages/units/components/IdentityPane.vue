<template>
  <view class="wizard">
    <view class="steps">
      <text :class="{ active:stage === 'select' }">① 选择房屋</text> ›
      <text :class="{ active:stage === 'check' || stage === 'proof' }">② {{ resident ? '确认申请' : '核验身份' }}</text> ›
      <text :class="{ active:stage === 'done' }">③ 办理结果</text>
    </view>
    <view v-show="stage === 'select'" class="card">
      <view class="title">红枫岭 · 选择房屋</view>
      <UnitPicker v-model="picked" @change="choose" />
    </view>
    <view v-if="stage !== 'select'" class="card">
      <view class="muted">红枫岭</view>
      <view class="title mt-16">{{ address }}</view>
      <view v-if="stage !== 'done'" class="link" @click="backToSelect">重新选择 ›</view>
    </view>
    <view v-if="stage === 'check'" class="card">
      <view v-if="resident">
        <view class="title">申请成为同住人</view>
        <view class="muted">申请将交由该房屋的产权业主审核，通过后即可关联房屋。</view>
      </view>
      <view v-else>
        <view class="title">本人姓名</view>
        <input v-model="name" class="field" maxlength="64" placeholder="请输入本人姓名" />
        <view class="muted mt-16">绑定手机 · {{ phone }}</view>
        <view class="muted mt-16">请填写业主清册登记的姓名。没有手机号或登记信息不一致时，可以提交产权证明。</view>
        <button class="btn btn--secondary mt-16" :disabled="busy" @click="toProof">提交证明材料</button>
      </view>
    </view>
    <view v-else-if="stage === 'proof'" class="card">
      <view class="title">{{ mismatch ? '自动核验未通过' : '提交证明材料' }}</view>
      <view class="muted">请填写产权人姓名并上传 1 至 5 张产权证明图片，由管理员审核。</view>
      <input v-model="name" class="field mt-16" maxlength="64" placeholder="产权人名字" />
      <view class="row mt-16">
        <view v-for="(proof,i) in proofs" :key="proof.id">
          <image class="thumb" mode="aspectFill" :src="proof.path" />
          <button class="btn btn--secondary btn--compact" :disabled="busy" @click="proofs.splice(i,1)">移除</button>
        </view>
      </view>
      <button class="btn btn--secondary mt-16" :disabled="busy" @click="upload">{{ proofs.length ? '已上传 ' + proofs.length + ' 张，继续添加' : '上传产权证明' }}</button>
      <button class="btn btn--secondary mt-16" :disabled="busy" @click="stage = 'check'">重新核对</button>
    </view>
    <view v-else-if="stage === 'done'" class="card">
      <view class="title">{{ result }}</view>
      <view class="muted">{{ success ? '已关联该房屋' : '提交成功，可在认证记录中查看进度。' }}</view>
    </view>
    <view class="dock">
      <button class="btn" :disabled="busy" @click="next">{{ action }}</button>
    </view>
  </view>
</template>
<script setup>
import { computed, ref, onMounted } from 'vue'
import { api } from '@/utils/api'
import UnitPicker from '@/components/UnitPicker.vue'
import { useAuthStore } from '@/store/auth'
import { ROLE_LABELS } from '@/utils/labels'
import { maskPhone, housingUrl } from '@/utils/menu'
const props = defineProps({ resident:Boolean })
const auth = useAuthStore()
const phone = computed(() => maskPhone(auth.me?.profile?.phone))
const stage = ref('select')
const picked = ref(null)
const address = ref('')
const name = ref('')
const proofs = ref([])
const mismatch = ref(false)
const busy = ref(false)
const success = ref(false)
const result = ref('')
const action = computed(() => ({
  select:'下一步', check:props.resident ? '申请成为同住人' : '提交核验',
  proof:'提交审核', done:success.value ? '查看我的房屋' : '查看认证记录'
})[stage.value])
const toast = title => uni.showToast({ title, icon:'none' })
onMounted(() => { if (!auth.me) auth.fetchMe().catch(() => null) })
function choose(room) { address.value = room.specific_part }
function backToSelect() {
  if (busy.value) return
  stage.value = 'select'
  mismatch.value = false
  proofs.value = []
}
function toProof() { stage.value = 'proof' }
function upload() {
  const count = 5 - proofs.value.length
  if (!count) return toast('最多上传 5 张产权证明')
  if (busy.value) return
  busy.value = true
  uni.chooseImage({
    count,
    fail:() => { busy.value = false },
    success:async ({ tempFilePaths }) => {
      try {
        for (const path of tempFilePaths.slice(0, count)) {
          const { id } = await api.upload(path, 'APPEAL_PROOF')
          proofs.value.push({ id, path })
        }
      } catch (e) { toast(e.message) }
      finally { busy.value = false }
    }
  })
}
async function next() {
  if (busy.value) return
  if (stage.value === 'done') return uni.redirectTo({ url:housingUrl(success.value ? '' : 'records') })
  if (!picked.value) return toast('请先选择房号')
  if (stage.value === 'select') { stage.value = 'check'; return }
  const owner = name.value.trim()
  const proof = stage.value === 'proof'
  if (!props.resident && !owner) return toast(proof ? '请输入产权人名字' : '请输入姓名')
  if (proof && !proofs.value.length) return toast('请先上传产权证明')
  busy.value = true
  try {
    if (props.resident) {
      await api.createResidentApplication({ unit_id:picked.value })
      result.value = '申请已提交，等待产权业主审批'
    } else if (proof) {
      await api.createAppeal({ unit_id:picked.value, owner_name:owner, proof_ids:proofs.value.map(p => p.id) })
      result.value = '已提交证明，等待人工审核'
      proofs.value = []
    } else {
      const data = await api.certify(picked.value, owner)
      success.value = true
      result.value = '认证成功，身份：' + (ROLE_LABELS[data.role] || data.role)
      await auth.fetchMe().catch(() => null)
    }
    stage.value = 'done'
    toast(result.value)
  } catch (e) {
    if (e.code === 'OWNER_NOT_MATCHED') {
      mismatch.value = true
      name.value = owner
      toProof()
      toast('姓名与手机号未能通过核对，请上传产权证明提交申诉')
    } else toast(e.message)
  } finally { busy.value = false }
}
</script>
<style scoped>
.steps { display:flex; justify-content:space-around; margin:28rpx 12rpx; font-size:26rpx; color:var(--muted); }
.active,.link { color:var(--accent-text); font-weight:650; }
.thumb { display:block; width:136rpx; height:136rpx; border-radius:var(--radius-sm); margin-bottom:8rpx; }
.wizard { padding-bottom:calc(160rpx + env(safe-area-inset-bottom)); }
.dock { position:fixed; bottom:0; left:0; right:0; padding:20rpx 28rpx calc(20rpx + env(safe-area-inset-bottom)); background:var(--bg); border-top:1px solid var(--line); }
</style>
