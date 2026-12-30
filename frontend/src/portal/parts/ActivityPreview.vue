<template>
  <section class="publish-preview">
    <small>发布预览 · 仅供核对，尚未发布</small>
    <h2>{{ form.title }}</h2>
    <p v-if="reason">{{ reason }}</p>
    <p>{{ form.description || form.content }}</p>
    <strong>{{ audience }}</strong>
    <p v-if="deadline">{{ formatDateTime(deadline) }} 截止</p>
    <p v-for="file in files" :key="file.id">附件 · {{ file.name }}</p>
    <section v-for="(q,i) in form.questions" :key="i" class="card">
      <strong>{{ i+1 }}. {{ q.title }}</strong>
      <p>{{ types[q.qtype] }} · {{ q.required?'必答':'选答' }}</p>
      <div v-if="['SINGLE','MULTI'].includes(q.qtype)">{{ q.options.join('、') }}</div>
    </section>
  </section>
</template>
<script setup>
import { formatDateTime } from '@/shared/format'
defineProps({ form:Object, files:Array, reason:String, audience:String, deadline:[String,Date] })
const types = { SINGLE:'单选', MULTI:'多选', AGREE_OPPOSE_ABSTAIN:'同意 / 反对 / 弃权', SCORE:'评分（1–5）', TEXT:'文字建议' }
</script>
<style scoped>
.publish-preview { overflow-wrap:anywhere; line-height:1.6 }
p { white-space:pre-wrap }
</style>
