<template>
  <view>
    <view v-if="subTab === 'appeal'" class="card">
      <view class="title">申请关联房屋</view>
      <view class="muted">如您是该房屋的业主，可填写相关信息并提交房屋证明材料，申请关联该房屋。提交的材料仅用于确认您在本小程序内的身份及相关功能权限。</view>
      <view v-if="prefillUnitId && !previousId">
        <button class="btn btn--secondary mt-16" :disabled="saving" @click="emit('back')">返回上一步</button>
      </view>
      <UnitPicker v-else-if="!pickedUnitId || !pickedLabel" v-model="pickedUnitId" @change="onUnitPicked" />
      <view v-if="pickedUnitId && pickedLabel" class="muted mt-16">已选择房屋：{{ pickedLabel }}</view>
      <view v-if="pickedUnitId && pickedLabel && !prefillUnitId" class="link" @click="reselect">重新选择房屋 ›</view>
      <view v-if="previousId" class="muted mt-16">原申请房屋：{{ previousUnit }} · 重新提交自 #{{ previousId }}</view>
      <view class="ui-label">产权人姓名</view>
      <input v-model="ownerName" :disabled="saving" class="field mt-16" maxlength="64" placeholder="请输入产权人姓名" />
      <view class="ui-label">房屋证明材料 · {{ proofs.length }} / {{ MAX_PROOFS }}</view>
      <view class="muted">请提供能体现产权人姓名及房屋信息的材料，建议遮挡与本次申请无关的个人敏感信息。</view>
      <view class="muted">支持 1–5 张 JPG 或 PNG 图片，每张不超过 10 MB。提交申请后才会上传。</view>
      <view v-for="(file, index) in proofs" :key="file.path" class="list-item row">
        <view class="proof-preview row" role="button" @click="previewProof(file.path)">
          <image class="proof-thumb" :src="file.path" mode="aspectFill" />
          <text class="link">预览第 {{ index + 1 }} 张</text>
        </view>
        <button class="btn btn--compact btn--secondary" :disabled="saving || picking" @click="chooseProof('camera', index)">重拍</button>
        <button class="btn btn--compact btn--danger" :disabled="saving || picking" @click="proofs.splice(index, 1)">删除</button>
      </view>
      <view v-if="proofs.length < MAX_PROOFS" class="proof-actions mt-16">
        <button class="btn btn--secondary" :disabled="saving || picking" @click="chooseProof('camera')">拍照上传</button>
        <button class="btn btn--secondary" :disabled="saving || picking" @click="chooseProof('album')">从相册选择</button>
      </view>
      <view v-else class="muted mt-16">已添加 5 张，可重拍或删除后重新添加。</view>
      <button class="btn mt-16" :disabled="saving || picking" @click="submitAppeal">提交申请</button>
    </view>

    <view v-else-if="subTab === 'mine'" class="card">
      <view class="title">房屋关联申请记录</view>
      <view v-if="recordState === 'error'" class="link" @click="loadMyAppeals">加载失败，点击重试</view>
      <view v-else-if="recordState === 'loading'" class="muted">正在加载…</view>
      <view v-else-if="!myAppeals.length" class="muted">暂无房屋关联申请</view>
      <view v-for="item in myAppeals" :key="item.id" class="list-item">
        <text>{{ item.unit?.specific_part }}</text>
        <text class="muted" style="margin-left: 12rpx">{{ statusLabel('appeal', item.status) }}</text>
        <view class="muted">提交 {{ formatDateTime(item.submitted_at) }}<text v-if="item.decided_at"> · 处理 {{ formatDateTime(item.decided_at) }}</text></view>
        <view v-if="item.withdrawn_at" class="muted">撤回 {{ formatDateTime(item.withdrawn_at) }}</view>
        <view v-if="item.previous_appeal_id" class="muted">重新提交自 #{{ item.previous_appeal_id }}</view>
        <view v-if="item.decided_at" class="muted">处理备注：{{ item.decision_note || '—' }}</view>
        <view v-if="item.status === 'REJECTED' && item.reject_reason" class="muted">驳回原因：{{ item.reject_reason }}</view>
        <button v-if="item.status === 'PENDING'" class="btn btn--danger btn--compact mt-16" @click="withdraw(item)">撤回</button>
        <button v-if="item.status === 'WITHDRAWN'" class="btn btn--compact mt-16" @click="resubmit(item)">重新提交</button>
      </view>
    </view>
  </view>
</template>

<script setup>
import { onMounted, ref, watch } from 'vue'
import UnitPicker from '@/components/UnitPicker.vue'
import { api } from '@/utils/api'
import { formatDateTime, statusLabel } from '@/utils/labels'

const props = defineProps({
  records:Boolean,
  prefillName: { type: String, default: '' },
  prefillUnitId: { type: Number, default: null },
  prefillUnitLabel: { type: String, default: '' }
})
const emit = defineEmits(['submitted', 'back'])

const subTab = ref(props.records ? 'mine' : 'appeal')
const pickedUnitId = ref(props.prefillUnitId || null)
const pickedLabel = ref(props.prefillUnitLabel || '')
const ownerName = ref('')
const proofs = ref([])
const previousId = ref(null)
const previousUnit = ref('')
const saving = ref(false)
const picking = ref(false)
const recordState = ref('loading')
const myAppeals = ref([])
const MAX_PROOFS = 5

function toast(title) {
  uni.showToast({ title, icon: 'none' })
}

const listOf = (data) => data?.results || data || []

function reselect() {
  if (saving.value) return
  pickedUnitId.value = null
  pickedLabel.value = ''
}
function onUnitPicked(payload) {
  pickedLabel.value = payload?.specific_part || payload?.label || ''
}

watch(pickedUnitId, (value) => {
  if (!value) pickedLabel.value = ''
})

async function loadMyAppeals() {
  recordState.value = 'loading'
  myAppeals.value = []
  try {
    myAppeals.value = listOf(await api.myAppeals())
    recordState.value = 'ready'
  } catch {
    recordState.value = 'error'
  }
}

function previewProof(path) {
  uni.previewImage({
    current: path, urls: proofs.value.map(file => file.path),
    fail: () => toast('照片预览失败，请重试')
  })
}

function showPickerError(error, camera) {
  const message = error?.errMsg || error?.message || ''
  if (error?.errno === 112 || /scope is not declared/i.test(message)) {
    return toast('图片隐私声明未生效，请联系管理员')
  }
  if (/privacy|隐私/i.test(message)) return toast('请同意微信隐私保护指引后再试')
  if (/cancel/i.test(message)) return
  if (/auth|permission|denied|deny|权限/i.test(message)) {
    return uni.showModal({
      title: camera ? '无法使用相机' : '无法访问相册',
      content: camera
        ? '请在手机设置中允许微信使用相机，并检查小程序的摄像头权限，或从相册选择图片。'
        : '请在手机设置中允许微信访问所需照片，或直接拍摄房屋证明材料。',
      showCancel: false, confirmText: '知道了'
    })
  }
  toast(camera ? '拍照失败，请稍后重试' : '选择图片失败，请稍后重试')
}

async function chooseProof(source, index = proofs.value.length) {
  if (saving.value || picking.value || index >= MAX_PROOFS) return
  if (typeof uni.chooseMedia !== 'function') return toast('当前环境不支持添加图片，请更新微信')
  const camera = source === 'camera'
  const count = camera ? 1 : MAX_PROOFS - proofs.value.length
  picking.value = true
  try {
    const result = await uni.chooseMedia({
      count, mediaType: ['image'], sourceType: [source], sizeType: ['compressed'],
      ...(camera ? { camera: 'back' } : {})
    })
    if (!result?.tempFiles?.length) return toast(camera ? '未获取到照片，请重拍' : '未获取到图片，请重新选择')
    let warning = ''
    for (const file of result.tempFiles.slice(0, count)) {
      const path = file?.tempFilePath
      if (!path || (file.fileType && file.fileType !== 'image') || !/\.(jpe?g|png)$/i.test(path)) {
        warning = '仅支持 JPG 或 PNG 图片'
      } else if (file.size > 10 * 1024 * 1024) {
        warning = camera ? '照片超过 10 MB，请重拍' : '已跳过超过 10 MB 的图片'
      } else if (proofs.value.some(entry => entry.path === path)) {
        warning = '已跳过重复图片'
      } else {
        // 重拍成功才替换旧照片，先前上传的附件编号不能复用。
        proofs.value.splice(index++, 1, { path, id: null })
      }
    }
    if (warning) toast(warning)
  } catch (error) {
    showPickerError(error, camera)
  } finally {
    picking.value = false
  }
}

async function submitAppeal() {
  if (saving.value || picking.value) return
  if (!pickedUnitId.value) return toast('请先选择房号')
  const name = ownerName.value.trim()
  if (!name) return toast('请输入产权人姓名')
  if (!proofs.value.length) return toast('请先拍摄或选择房屋证明材料')
  saving.value = true
  try {
    for (const file of proofs.value) {
      if (!file.id) file.id = (await api.upload(file.path, 'APPEAL_PROOF')).id
    }
    await api.createAppeal({
      unit_id: pickedUnitId.value,
      owner_name: name,
      proof_ids: proofs.value.map((file) => file.id),
      ...(previousId.value ? { previous_appeal_id: previousId.value } : {})
    })
    toast('房屋关联申请已提交')
    proofs.value = []
    pickedUnitId.value = null
    pickedLabel.value = ''
    ownerName.value = ''
    previousId.value = null
    previousUnit.value = ''
    if (props.prefillUnitId) { emit('submitted'); return }
    await loadMyAppeals()
    subTab.value = 'mine'
    emit('submitted')
  } catch (e) {
    toast(e.message)
  } finally {
    saving.value = false
  }
}

function resubmit(item) {
  previousId.value = item.id
  pickedUnitId.value = item.unit?.unit_id || null
  pickedLabel.value = item.unit?.specific_part || ''
  previousUnit.value = item.unit?.specific_part || ''
  ownerName.value = ''
  proofs.value = []
  subTab.value = 'appeal'
}

function withdraw(item) {
  uni.showModal({
    title: '撤回房屋关联申请',
    content: '撤回后无法恢复这条房屋关联申请，可修改信息后重新提交。确认撤回？',
    confirmText: '确认撤回',
    success: async ({ confirm }) => {
      if (!confirm) return
      try {
        await api.withdrawAppeal(item.id)
        await loadMyAppeals()
        toast('已撤回')
      } catch (error) {
        toast(error.message)
      }
    }
  })
}

// 自动关联未完成时带入姓名，切换到“申请关联房屋”。
watch(() => props.prefillName, (name) => {
  if (!name) return
  ownerName.value = name
  subTab.value = 'appeal'
}, { immediate: true })

onMounted(() => { if (props.records) loadMyAppeals() })
</script>

<style scoped>
.proof-actions { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16rpx; }
.proof-actions .btn { width: 100%; padding: 12rpx 4rpx; }
.proof-preview { flex: 1; min-width: 0; }
.proof-thumb { width: 96rpx; height: 112rpx; border-radius: var(--radius-sm); }
</style>
