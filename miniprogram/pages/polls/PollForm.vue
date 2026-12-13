<template>
  <view class="card">
    <view class="title">发起投票/调查</view>
    <picker :range="['调查', '业主代表投票']" :value="kindIndex" @change="kindIndex = Number($event.detail.value)">
      <view class="field">{{ kindIndex === 0 ? '调查' : '业主代表投票' }}</view>
    </picker>
    <picker v-if="kindIndex === 0" class="mt-16" :range="['仅产权业主', '产权业主和同住人']" :value="scopeIndex" @change="scopeIndex = Number($event.detail.value)">
      <view class="field">{{ scopeIndex === 0 ? '仅产权业主' : '产权业主和同住人' }}</view>
    </picker>
    <input v-model="title" class="field mt-16" placeholder="标题" />
    <input v-model="description" class="field mt-16" placeholder="说明（选填）" />
    <DeadlineFields v-model:date="date" v-model:time="time" class="mt-16" />
    <view v-for="(question, index) in questions" :key="question.key" class="list-item">
      <input v-model="question.title" class="field" :placeholder="'题目 ' + (index + 1)" />
      <picker class="mt-16" :range="types" range-key="label" :value="question.type" @change="changeType(question, $event)">
        <view class="field">{{ types[question.type].label }}</view>
      </picker>
      <label class="row mt-16">必答 <switch :checked="question.required" @change="question.required = $event.detail.value" /></label>
      <template v-if="isChoice(question)">
        <input v-for="(_, option) in question.options" :key="option" v-model="question.options[option]"
          class="field mt-16" :placeholder="'选项 ' + (option + 1)" />
        <button class="btn btn--compact btn--secondary mt-16" @click="question.options.push('')">加选项</button>
      </template>
      <button v-if="questions.length > 1" class="btn btn--compact btn--danger mt-16" @click="questions.splice(index, 1)">删除题目</button>
    </view>
    <button class="btn btn--compact btn--secondary mt-16" @click="questions.push(newQuestion())">加题目</button>
    <view class="row mt-16">
      <button class="btn btn--secondary btn--compact" :disabled="saving" @click="$emit('cancel')">取消</button>
      <button class="btn btn--compact" :disabled="saving" @click="submit">提交</button>
    </view>
  </view>
</template>

<script setup>
import { ref } from 'vue'
import { api } from '@/utils/api'
import DeadlineFields from '@/components/DeadlineFields.vue'

const emit = defineEmits(['cancel', 'saved'])
const types = [
  { label: '同意/反对/弃权', value: 'AGREE_OPPOSE_ABSTAIN' },
  { label: '单选', value: 'SINGLE' },
  { label: '多选', value: 'MULTI' },
  { label: '打分（1~5）', value: 'SCORE' },
  { label: '文本', value: 'TEXT' }
]
const title = ref('')
const description = ref('')
const date = ref('')
const time = ref('')
const kindIndex = ref(0)
const scopeIndex = ref(1)
const saving = ref(false)
let key = 0

function newQuestion() {
  return { key: ++key, title: '', type: 0, required: true, options: [] }
}
const questions = ref([newQuestion()])
const isChoice = question => ['SINGLE', 'MULTI'].includes(types[question.type].value)

function changeType(question, event) {
  question.type = Number(event.detail.value)
  question.options = isChoice(question) ? ['', ''] : []
}

async function submit() {
  if (saving.value) return
  const deadline = date.value && time.value ? new Date(date.value + 'T' + time.value + ':00') : null
  saving.value = true
  try {
    await api.createPoll({
      kind: kindIndex.value === 0 ? 'SURVEY' : 'REP_VOTE',
      ...(kindIndex.value === 0 ? { survey_scope: scopeIndex.value === 0 ? 'OWNERS_ONLY' : 'OWNERS_AND_RESIDENTS' } : {}),
      title: title.value,
      description: description.value,
      deadline: deadline ? deadline.toISOString() : '',
      questions: questions.value.map(question => ({
        title: question.title, qtype: types[question.type].value, required: question.required,
        options: isChoice(question) ? question.options.map(option => option.trim()) : []
      }))
    })
    uni.showToast({ title: '已创建', icon: 'none' })
    emit('saved')
  } catch (error) {
    uni.showToast({ title: error.message, icon: 'none' })
  } finally {
    saving.value = false
  }
}
</script>
