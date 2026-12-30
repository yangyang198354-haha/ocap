<template>
  <div class="phone-work">
    <section v-for="(r,i) in rows.slice(0,limit)" :key="i" class="card stack">
      <div class="pair"><b>{{ r.category || '未匹配类型' }}</b><strong>¥{{ r.amount ?? '—' }}</strong></div>
      <small>第 {{ r.line_no || i+1 }} 条 · {{ r.occurred_on }} {{ state && r.status ? state(r.status) : '' }}</small>
      <span v-if="r.purpose || r.source_note">{{ r.purpose || r.source_note }}</span>
      <small v-if="r.remark">{{ r.remark }}</small>
      <small v-if="r.error_message">{{ r.error_message }}</small>
    </section>
    <el-button v-if="rows.length>limit" @click="limit+=20">加载更多 · {{ limit }} / {{ rows.length }}</el-button>
  </div>
</template>
<script setup>
import { ref } from 'vue'
defineProps({rows:{type:Array,default:()=>[]},state:Function})
const limit=ref(20)
</script>
