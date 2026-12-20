<template>
  <view>
    <view v-for="(q,i) in questions" :id="'q-'+q.id" :key="q.id" class="wb-card">
      <view class="ui-between wb-note"><text>第 {{ i+1 }} 题 · {{ names[q.qtype] }}</text><text class="wb-tag">{{ q.required ? '必答' : '选答' }}</text></view>
      <view class="wb-title question">{{ q.title }}</view>
      <textarea v-if="q.qtype==='TEXT'" class="wb-field writing" :value="answers[q.id] || ''" maxlength="200" placeholder="写下您的建议（最多 200 字）"
        :disabled="readonly" :cursor-spacing="110" @input="$emit('change',q.id,$event.detail.value)" />
      <view v-else :class="{scores:q.qtype==='SCORE'}">
        <button v-for="o in choices(q)" :key="o.value" class="answer" :class="{marked:chosen(q,o.value)}"
          :disabled="readonly" :aria-pressed="chosen(q,o.value)" @click="select(q,o.value)">
          <text v-if="q.qtype!=='SCORE'" class="indicator" :class="{multi:q.qtype==='MULTI'}">{{ chosen(q,o.value) ? '✓' : '' }}</text>
          <text>{{ o.label }}</text>
        </button>
      </view>
      <view v-if="q.qtype==='SCORE'" class="ui-between wb-note"><text>1 分</text><text>5 分</text></view>
      <view v-if="invalid===q.id" class="ui-error">请先完成这道必答题</view>
    </view>
  </view>
</template>
<script setup>
import { names,choices } from './pollPresentation'
const props=defineProps({ questions:Array,answers:{type:Object,default:()=>({})},readonly:Boolean,invalid:Number })
const emit=defineEmits(['change'])
function chosen(q,value) {
  const old=props.answers[q.id]
  return q.qtype==='MULTI' ? (old || []).includes(value) : old===value
}
function select(q,value) {
  if (props.readonly) return
  const old=props.answers[q.id] || []
  const marked=chosen(q,value)
  if (q.qtype==='MULTI') emit('change',q.id,marked ? old.filter(x=>x!==value) : [...old,value])
  else emit('change',q.id,marked && !q.required ? '' : value)
}
</script>
<style scoped>
.question {margin:12px 0;line-height:1.6}
.writing {height:112px}
.answer {display:flex;align-items:center;justify-content:flex-start;gap:10px;width:100%;min-height:48px;padding:10px 12px;margin:8px 0 0;background:var(--bg);border:1px solid var(--line);border-radius:var(--ui-control);font-size:15px;color:var(--text);text-align:left;line-height:1.5}
.answer::after {border:0}
.indicator {flex:none;width:19px;height:19px;line-height:19px;text-align:center;border:1px solid var(--muted);border-radius:50%}
.multi {border-radius:4px}
.answer.marked {border-color:var(--accent);color:var(--accent);font-weight:600}
.marked .indicator,.scores .marked {background:var(--ui-fill);color:var(--on-accent);border-color:transparent}
.scores {display:flex;gap:6px;margin-bottom:6px}
.scores .answer {flex:1;justify-content:center;padding:0}
</style>
