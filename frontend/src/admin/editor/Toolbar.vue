<template>
  <div class="re-toolbar" aria-label="编辑工具">
    <div class="toolbar-row toolbar-insert" role="group" aria-label="插入内容">
      <span class="toolbar-label">插入</span>
      <el-button text size="small" :disabled="!editor" @click="$emit('pick-media', 'image')">图片</el-button>
      <el-button text size="small" :disabled="!editor" @click="$emit('pick-media', 'video')">视频</el-button>
      <el-button text size="small" :disabled="!editor" @click="$emit('request-link')">链接</el-button>
      <el-button text size="small" :disabled="!editor" @click="run('setHorizontalRule')">分割线</el-button>
      <el-button text size="small" :disabled="!editor" @click="$emit('page-break')">分页</el-button>
    </div>
    <div class="toolbar-row toolbar-format" role="group" aria-label="文字与段落格式">
      <div class="toolbar-group" role="group" aria-label="编辑历史">
        <el-button text size="small" title="撤销" :disabled="!editorState || !editor?.can().undo()" @click="run('undo')">撤销</el-button>
        <el-button text size="small" title="重做" :disabled="!editorState || !editor?.can().redo()" @click="run('redo')">重做</el-button>
        <el-button text size="small" :disabled="!editor" @click="$emit('clear-format')">清除格式</el-button>
      </div>
      <div class="toolbar-group" role="group" aria-label="文字样式">
        <el-select :model-value="heading" size="small" class="paragraph-style" aria-label="段落样式"
                   :disabled="!editor" @change="setHeading">
          <el-option label="正文" :value="0" />
          <el-option v-for="n in 4" :key="n" :label="`标题${n}`" :value="n" />
        </el-select>
        <el-input v-model.number="fontSize" size="small" class="format-value" placeholder="字号" aria-label="字号"
                  :disabled="!editor" @change="setFontSize" />
        <el-button v-for="mark in marks" :key="mark.name" text size="small" :class="'mark-' + mark.name"
                   :title="mark.title" :aria-label="mark.title" :aria-pressed="isActive(mark.name)"
                   :disabled="!editor" @click="run(mark.command)">{{ mark.label }}</el-button>
      </div>
      <div class="toolbar-group" role="group" aria-label="段落格式">
        <el-button v-for="align in aligns" :key="align.value" text size="small" :title="align.label"
                   :aria-label="align.label" :aria-pressed="isActive('paragraph', { textAlign: align.value }) || isActive('heading', { textAlign: align.value })"
                   :disabled="!editor" @click="run('setTextAlign', align.value)">{{ align.short }}</el-button>
        <el-button text size="small" :disabled="!canIndent" :aria-pressed="indented"
                   title="切换首行缩进两字" @click="toggleIndent">首行两字</el-button>
        <el-input v-model.number="lineHeight" size="small" class="format-value" placeholder="行距" aria-label="行距"
                  :disabled="!editor" @change="setLineHeight" />
      </div>
      <div class="toolbar-group" role="group" aria-label="列表与引用">
        <el-button text size="small" title="无序列表" aria-label="无序列表" :aria-pressed="isActive('bulletList')"
                   :disabled="!editor" @click="run('toggleBulletList')">无序</el-button>
        <el-button text size="small" title="有序列表" aria-label="有序列表" :aria-pressed="isActive('orderedList')"
                   :disabled="!editor" @click="run('toggleOrderedList')">有序</el-button>
        <el-button text size="small" :aria-pressed="isActive('blockquote')" :disabled="!editor" @click="run('toggleBlockquote')">引用</el-button>
      </div>
      <details class="toolbar-more">
        <summary>更多格式</summary>
        <div class="toolbar-options">
          <span class="color-field" title="文字色">
            <span>文字色</span>
            <el-color-picker v-model="color" size="small" color-format="hex" :show-alpha="false"
                             :predefine="palette" @change="setColor" />
            <el-button size="small" link @click="clearColor">清除</el-button>
          </span>
          <span class="color-field" title="背景色">
            <span>背景色</span>
            <el-color-picker v-model="background" size="small" color-format="hex" :show-alpha="false"
                             :predefine="palette" @change="setBackground" />
            <el-button size="small" link @click="clearBackground">清除</el-button>
          </span>
        </div>
      </details>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, shallowRef, watch } from 'vue'
import { COLOR_PALETTE as palette, toHexColor } from './colors.js'

const props = defineProps({ editor: { type: Object, default: null } })
defineEmits(['pick-media', 'page-break', 'request-link', 'clear-format'])

const marks = [
  { name: 'bold', label: 'B', title: '加粗', command: 'toggleBold' },
  { name: 'italic', label: 'I', title: '斜体', command: 'toggleItalic' },
  { name: 'underline', label: 'U', title: '下划线', command: 'toggleUnderline' },
  { name: 'strike', label: 'S', title: '删除线', command: 'toggleStrike' }
]
const aligns = [
  { value: 'left', short: '左', label: '左对齐' },
  { value: 'center', short: '中', label: '居中' },
  { value: 'right', short: '右', label: '右对齐' },
  { value: 'justify', short: '两端', label: '两端对齐' }
]
const editorState = shallowRef(null)
const paragraphIndent = computed(() => {
  const state = editorState.value
  if (!state) return null
  const { selection, doc } = state
  if (selection.empty) {
    const { parent } = selection.$from
    return parent.type.name === 'paragraph' ? parent.attrs.firstLineIndent === true : null
  }
  let indent = null
  doc.nodesBetween(selection.from, selection.to, (node) => {
    if (node.type.name !== 'paragraph') return
    indent = indent !== false && node.attrs.firstLineIndent === true
    return false
  })
  return indent
})
const canIndent = computed(() => paragraphIndent.value !== null)
const indented = computed(() => paragraphIndent.value === true)
const color = ref('')
const background = ref('')
const fontSize = ref('')
const lineHeight = ref('')

const heading = computed(() => {
  for (let n = 1; n <= 4; n += 1) if (isActive('heading', { level: n })) return n
  return 0
})

watch(() => props.editor, (editor, _previous, onCleanup) => {
  const sync = () => {
    editorState.value = editor?.state || null
    const attrs = editor?.getAttributes('textStyle') || {}
    color.value = toHexColor(attrs.color) || ''
    background.value = toHexColor(attrs.backgroundColor) || ''
    fontSize.value = (attrs.fontSize || '').replace('px', '')
    lineHeight.value = attrs.lineHeight || ''
  }
  sync()
  editor?.on('transaction', sync)
  onCleanup(() => editor?.off('transaction', sync))
}, { immediate: true })

function isActive(name, attributes) {
  return !!editorState.value && !!props.editor?.isActive(name, attributes)
}
function toggleIndent() {
  if (!canIndent.value) return
  props.editor.chain().focus().updateAttributes('paragraph', { firstLineIndent: indented.value ? null : true }).run()
}
function run(command, arg) {
  if (!props.editor) return
  const chain = props.editor.chain().focus()
  chain[command](arg).run()
}
function setHeading(level) {
  if (!props.editor) return
  const chain = props.editor.chain().focus()
  if (!level) chain.setParagraph().run()
  else chain.toggleHeading({ level }).run()
}
// 取色器输出 #rrggbb；经 toHexColor 再次确认，不合规则不设置（ADR-062）
function setColor(value) {
  if (!props.editor) return
  const hex = toHexColor(value)
  if (!hex) {
    clearColor()
    return
  }
  props.editor.chain().focus().setColor(hex).run()
}
function setBackground(value) {
  if (!props.editor) return
  const hex = toHexColor(value)
  if (!hex) {
    clearBackground()
    return
  }
  props.editor.chain().focus().setBackgroundColor(hex).run()
}
function clearColor() {
  color.value = ''
  props.editor?.chain().focus().unsetColor().run()
}
function clearBackground() {
  background.value = ''
  props.editor?.chain().focus().unsetBackgroundColor().run()
}
function setFontSize(value) {
  if (!props.editor || !value) return
  props.editor.chain().focus().setFontSize(`${value}px`).run()
}
function setLineHeight(value) {
  if (!props.editor || !value) return
  props.editor.chain().focus().setLineHeight(value).run()
}
</script>

<style scoped>
.re-toolbar {
  position: sticky; top: var(--topbar-h); z-index: 2;
  background: var(--surface); border-bottom: 1px solid var(--line);
}
.toolbar-row { display: flex; align-items: center; flex-wrap: wrap; gap: 4px; padding: 5px 12px; }
.toolbar-insert { border-bottom: 1px solid var(--line); }
.toolbar-label { color: var(--muted); font-size: 12px; margin-inline-end: 4px; }
.toolbar-group {
  display: flex; align-items: center; flex-wrap: wrap; gap: 3px;
  padding-inline-end: 6px; border-inline-end: 1px solid var(--line);
}
.toolbar-row :deep(.el-button) { min-height: 32px; margin: 0; border-radius: var(--radius-sm); padding: 0 7px; }
.toolbar-row :deep(.el-button[aria-pressed="true"]) { background: var(--surface-tint); color: var(--accent-text); }
.toolbar-row :deep(.el-select__wrapper), .toolbar-row :deep(.el-input__wrapper) { min-height: 30px; padding-inline: 6px; }
.paragraph-style { width: 72px; }
.format-value { width: 54px; }
.mark-bold { font-weight: 800; }
.mark-italic { font-style: italic; }
.mark-underline { text-decoration: underline; }
.mark-strike { text-decoration: line-through; }
.toolbar-more[open] { flex-basis: 100%; }
.toolbar-more summary { cursor: pointer; color: var(--accent-text); font-size: 13px; padding: 5px; }
.toolbar-options { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-top: 4px; }
.color-field { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; }
@media (pointer: coarse) {
  .toolbar-row :deep(.el-button), .toolbar-row :deep(.el-select__wrapper), .toolbar-row :deep(.el-input__wrapper) { min-height: var(--hit-min); }
}
</style>
