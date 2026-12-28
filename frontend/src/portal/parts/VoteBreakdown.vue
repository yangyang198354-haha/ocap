<template>
  <div class="tally">
    <div class="figures">
      <span>同意 <b>{{ share.agree }}</b></span>
      <span>反对 <b>{{ share.disagree }}</b></span>
      <span>弃权 <b>{{ share.abstain }}</b></span>
    </div>
    <div v-if="share.total" class="distribution" aria-hidden="true">
      <i :style="{width:share.agreePct+'%'}" /><i :style="{width:share.disagreePct+'%'}" /><i :style="{width:share.abstainPct+'%'}" />
    </div>
    <div class="community-line muted">
      <small v-if="base">表决基数 {{ base }} 人，至少 {{ required || Math.floor(base/2)+1 }} 票同意通过</small>
      <el-tag v-if="passed!=null" :type="passed?'success':'danger'">{{ passed?'已通过':'未通过' }}</el-tag>
    </div>
  </div>
</template>
<script setup>
import { computed } from 'vue'
import { voteShare } from '@/shared/voteShare'
const props=defineProps({ counts:Object,base:Number,required:Number,passed:{type:Boolean,default:null} })
const share=computed(()=>voteShare(props.counts))
</script>
<style scoped>
.tally{margin:14px 0}
.figures{display:grid;grid-template-columns:repeat(3,1fr)}
.figures span{display:flex;flex-direction:column-reverse;align-items:center;font-size:13px;font-weight:550}
.figures span+span{border-left:1px solid var(--line)}
.figures b{font-size:26px;font-variant-numeric:tabular-nums}
.figures span:first-child{color:var(--success)}
.figures span:nth-child(2){color:var(--danger)}
.figures span:last-child{color:var(--muted)}
.distribution{display:flex;overflow:hidden;height:7px;border-radius:4px;margin:14px 0}
.distribution i{background:var(--success)}
.distribution i:nth-child(2){background:var(--danger)}
.distribution i:last-child{background:var(--muted)}
</style>
