<!-- MOD-123 / MOD-146：房屋关联申请提交时一并上传房屋证明材料。 -->
<template>
  <div id="appeal">
    <h2 class="title">申请关联房屋</h2>
    <p class="muted">如您是该房屋的业主，可填写相关信息并提交房屋证明材料，申请关联该房屋。提交的材料仅用于确认您在本平台内的身份及相关功能权限。</p>
    <UnitCascader v-if="!guidedUnit" :key="cascaderKey" v-model="appealUnitId" />
    <div v-if="!guidedUnit" class="row" style="margin-top: 10px">
      <el-input v-model="appeal.ownerName" maxlength="64" placeholder="请输入产权人姓名" style="width: 220px" />
    </div>
    <p class="muted">请提供能体现产权人姓名及房屋信息的材料，建议遮挡与本次申请无关的个人敏感信息。</p>
    <p class="muted">支持 1–5 份 JPG、PNG 或 PDF 文件，每份不超过 10 MB。</p>
    <div class="row" style="margin-top: 10px">
      <el-upload
        ref="uploadRef"
        :show-file-list="false"
        :auto-upload="false"
        :on-change="onPick"
        multiple
        accept=".jpg,.jpeg,.png,.pdf"
      >
        <el-button>选择房屋证明材料</el-button>
      </el-upload>
      <span class="muted">已选 {{ staged.length }} 份（最多 {{ MAX_FILES }} 份，提交前不会上传）</span>
    </div>
    <ul v-if="staged.length" class="staged-list">
      <li v-for="entry in staged" :key="entry.id" class="staged-item">
        <span>{{ entry.file.name }}</span>
        <span class="muted">{{ typeText(entry.file) }} · {{ sizeText(entry.file) }}</span>
        <el-button size="small" link @click="removeStaged(entry.id)">移除</el-button>
      </li>
    </ul>
    <div v-if="!guidedUnit" class="row" style="margin-top: 10px">
      <el-button type="primary" :loading="submitting" @click="submitAppeal">提交申请</el-button>
    </div>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { unitApi } from '@/shared/api'
import { errorText } from '@/shared/format'
import { useHousingStore } from '@/stores/housing'
import UnitCascader from '../parts/UnitCascader.vue'

const props = defineProps({ guidedUnit:Number, guidedName:String, prefill: { type: Object, default: null } })
const emit = defineEmits(['submitted'])

const MAX_FILES = 5
const MAX_BYTES = 10 * 1024 * 1024
const ALLOWED_EXT = ['jpg', 'jpeg', 'png', 'pdf']
const OWNER_NAME_MAX = 64

const store = useHousingStore()
const appealUnitId = ref(null)
const cascaderKey = ref(0)
const appeal = reactive({ ownerName: '' })
// 页面内暂存（刷新即空，Q-B18-30=A）：选择阶段不向服务器发送任何文件
const staged = ref([])
const previousAppealId = ref(null)
const uploadRef = ref(null)
const submitting = ref(false)
let seq = 0

function applyPrefill(value) {
  if (!value || !value.nonce) return
  appealUnitId.value = value.unitId || null
  appeal.ownerName = value.ownerName || ''
  previousAppealId.value = value.previousAppealId || null
  cascaderKey.value += 1
}

watch(() => props.prefill, applyPrefill, { deep: true })

const extOf = (file) => {
  const name = String(file?.name || '')
  const dot = name.lastIndexOf('.')
  return dot >= 0 ? name.slice(dot + 1).toLowerCase() : ''
}
const typeText = (file) => extOf(file).toUpperCase() || '未知'
const sizeText = (file) => {
  const size = Number(file?.size) || 0
  return size >= 1024 * 1024 ? `${(size / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(size / 1024))} KB`
}

function onPick(uploadFile) {
  const file = uploadFile?.raw
  if (!file || uploadFile.status !== 'ready') return
  if (staged.value.length >= MAX_FILES) return ElMessage.warning(`最多 ${MAX_FILES} 份`)
  if (!ALLOWED_EXT.includes(extOf(file))) return ElMessage.warning('仅支持 jpg/png/pdf')
  if (file.size > MAX_BYTES) return ElMessage.warning('单个文件不超过10MB')
  staged.value.push({ id: ++seq, file })
  uploadRef.value?.clearFiles?.()
}

function removeStaged(id) {
  staged.value = staged.value.filter((entry) => entry.id !== id)
}

async function submitAppeal() {
  if (submitting.value) return
  const ownerName = (props.guidedName ?? appeal.ownerName).trim()
  if (props.guidedUnit) appealUnitId.value = props.guidedUnit
  if (!appealUnitId.value) return ElMessage.warning('请选择到具体户')
  if (!ownerName) return ElMessage.warning('请输入产权人姓名')
  if (ownerName.length > OWNER_NAME_MAX) return ElMessage.warning(`产权人姓名不超过 ${OWNER_NAME_MAX} 字`)
  if (!staged.value.length) return ElMessage.warning('请至少选择 1 份房屋证明材料')
  const form = new FormData()
  form.append('unit_id', String(appealUnitId.value))
  form.append('owner_name', ownerName)
  if (previousAppealId.value) form.append('previous_appeal_id', String(previousAppealId.value))
  staged.value.forEach((entry) => form.append('files', entry.file))
  submitting.value = true
  try {
    await unitApi.submitAppeal(form)
    ElMessage.success('房屋关联申请已提交，等待管理员审核')
    staged.value = []
    appeal.ownerName = ''
    appealUnitId.value = null
    previousAppealId.value = null
    cascaderKey.value += 1
    await store.loadLists().catch(() => ElMessage.warning('已提交，请刷新查看最新记录'))
    emit('submitted')
  } catch (e) {
    // 失败保留专有部分、名字与暂存文件，便于修改后重新提交
    ElMessage.error(errorText(e))
  } finally {
    submitting.value = false
  }
}

// 自动关联未完成转来时，姓名由仓库带入（只带姓名，房屋需重新选择）
onMounted(() => {
  if (props.guidedUnit) return
  const name = store.consumePrefillOwnerName()
  if (name) appeal.ownerName = name
  applyPrefill(props.prefill)
})
defineExpose({ submitAppeal, staged })
</script>

<style scoped>
.staged-list { list-style: none; margin: 10px 0 0; padding: 0; display: flex; flex-direction: column; gap: 6px; }
.staged-item { display: flex; align-items: center; gap: 12px; }
</style>
