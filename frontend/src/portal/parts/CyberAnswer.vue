<template>
  <template v-for="(block,i) in blocks" :key="i">
    <div v-if="block.rows" class="table-wrap">
      <table>
        <tr v-for="(row,r) in block.rows" :key="r">
          <component :is="r ? 'td' : 'th'" v-for="(cell,c) in row" :key="c">{{ cell }}</component>
        </tr>
      </table>
    </div>
    <component :is="block.title ? 'h3' : 'p'" v-else>
      <template v-for="(part,j) in block.parts" :key="j">
        <button v-if="part.refIndex != null" class="inline-source" :aria-label="'参考资料 '+(part.refIndex+1)" @click="$emit('cite',part.refIndex)">{{ part.value }}</button>
        <strong v-else-if="part.bold">{{ part.value }}</strong>
        <template v-else>{{ part.value }}</template>
      </template>
    </component>
  </template>
</template>

<script setup>
import { computed } from 'vue'
const props = defineProps({ text:String, sources:Array })
defineEmits(['cite'])
const blocks = computed(() => responseBlocks(props.text, props.sources))

// 与 main 小程序的 cyberPresentation 保持一致，仅关联当前回应中存在的引用。
function responseBlocks(text, sources) {
  const lines = (text || '').split('\n')
  const blocks = []
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i]
    if (/^\s*\|.*\|\s*$/.test(line) && /^\s*\|(?:\s*:?-{2,}:?\s*\|)+\s*$/.test(lines[i+1] || '')) {
      const cells = row => row.trim().slice(1, -1).split('|').map(s => s.trim())
      const rows = [cells(line)]
      i++
      while (/^\s*\|.*\|\s*$/.test(lines[i+1] || '')) rows.push(cells(lines[++i]))
      blocks.push({ rows })
      continue
    }
    if (!line.trim()) continue
    const title = /^#{1,6}\s+/.test(line)
    const parts = line.replace(/^#{1,6}\s+/, '').replace(/^[-*]\s+/, '• ')
      .split(/(\[\d{1,3}\]|\*\*[^*]+\*\*)/).filter(Boolean).map(value => {
        const n = /^\[(\d+)\]$/.exec(value)
        if (n && sources?.[Number(n[1])-1]) return { value, refIndex: Number(n[1])-1 }
        return value.startsWith('**') && value.endsWith('**') ? { value: value.slice(2, -2), bold: true } : { value }
      })
    blocks.push({ parts, title })
  }
  return blocks
}
</script>

<style scoped>
.table-wrap { overflow:auto; max-width:100%; margin:16px 0 }
table { border-collapse:collapse; width:100%; text-align:left }
td,th { padding:8px 12px; border:1px solid var(--line); min-width:6em }
th { background:var(--panel) }
h3,p { margin:12px 0 }
h3 { font-size:1.08em }
.inline-source { background:var(--hover); border:0; border-radius:5px; padding:3px 6px; cursor:pointer; color:var(--a); vertical-align:super }
</style>
