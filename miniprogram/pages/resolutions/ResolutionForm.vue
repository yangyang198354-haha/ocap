<template>
  <view class="card">
    <view class="title">{{ withdrawn ? '重新提交决议' : '发起决议' }}</view>
    <view v-if="origin" class="muted">重新发起自 {{ origin.title }}</view>
    <input v-model="title" class="field mt-16" placeholder="标题" />
    <textarea v-model="content" class="field content mt-16" placeholder="内容" />
    <picker class="mt-16" :range="flows" range-key="label" :value="flowIndex" @change="flowIndex = Number($event.detail.value)">
      <view class="field">{{ flows[flowIndex]?.label || '审批流程' }}</view>
    </picker>
    <template v-if="needDeadline">
      <view v-if="minutes" class="muted mt-16">表决窗口不少于 {{ minutes }} 分钟</view>
      <DeadlineFields v-model:date="date" v-model:time="time" class="mt-16" />
    </template>
    <template v-if="!withdrawn">
      <button class="btn btn--compact btn--secondary mt-16" :disabled="saving || uploading" @click="chooseAttachment">上传附件</button>
      <view v-if="attachments.length" class="muted">{{ attachments.length }} 个附件</view>
    </template>
    <view class="row mt-16">
      <button class="btn btn--compact btn--secondary" :disabled="saving || uploading" @click="$emit('cancel')">取消</button>
      <button class="btn btn--compact" :disabled="saving || uploading" @click="submit">提交</button>
    </view>
  </view>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { api } from '@/utils/api'
import DeadlineFields from '@/components/DeadlineFields.vue'

const props = defineProps({ origin: Object, withdrawn: Object })
const emit = defineEmits(['cancel', 'saved'])
const previous = props.withdrawn || props.origin
const title = ref(previous?.title || '')
const content = ref(previous?.content || '')
const date = ref('')
const time = ref('')
const flowIndex = ref(-1)
const flows = ref([])
const minutes = ref(0)
const saving = ref(false)
const uploading = ref(false)
const attachments = ref([])
const needDeadline = computed(() => flows.value[flowIndex.value]?.mode === 'HALF_MAJORITY')

function toast(title) {
  uni.showToast({ title, icon: 'none' })
}

function chooseAttachment() {
  const receive = async ({ tempFiles }) => {
    uploading.value = true
    try {
      for (const file of tempFiles) {
        const result = await api.upload(file.path || file.tempFilePath, 'RESOLUTION')
        attachments.value.push(result.id)
      }
    } catch (error) {
      toast(error.message)
    } finally {
      uploading.value = false
    }
  }
  if (uni.chooseMessageFile) uni.chooseMessageFile({ count: 5, type: 'all', success: receive })
  else uni.chooseImage({ count: 5, success: receive })
}

async function submit() {
  if (saving.value || uploading.value) return
  const flow = flows.value[flowIndex.value]
  if (!flow) return toast('请选择审批流程')
  if (needDeadline.value && (!date.value || !time.value)) return toast('请选择表决截止时间')
  saving.value = true
  try {
    const body = {
      title: title.value,
      content: content.value,
      approval_flow_id: flow.id,
      ...(needDeadline.value ? { vote_deadline: new Date(date.value + 'T' + time.value + ':00').toISOString() } : {})
    }
    await (props.withdrawn ? api.resubmitResolution(props.withdrawn.id, body) : api.createResolution({
      ...body,
      attachment_ids: attachments.value,
      ...(props.origin ? { origin_id: props.origin.id } : {})
    }))
    toast('已提交审批')
    emit('saved')
  } catch (error) {
    toast(error.message)
  } finally {
    saving.value = false
  }
}

onMounted(async () => {
  const [flowResult, limitResult] = await Promise.allSettled([api.flows('RESOLUTION'), api.limits()])
  if (flowResult.status === 'fulfilled') {
    const rows = flowResult.value.results || flowResult.value || []
    flows.value = rows.map(flow => ({ ...flow, label: flow.name + '（' + (flow.mode === 'HALF_MAJORITY' ? '半数以上参与者同意' : '指定负责人') + '）' }))
  }
  if (limitResult.status === 'fulfilled') minutes.value = limitResult.value.vote_min_window_minutes
})
</script>

<style scoped>
.content { width: 100%; padding: 8px; }
</style>
