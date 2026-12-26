<template>
  <div class="re-toolbar" aria-label="编辑工具">
    <div class="toolbar-row toolbar-insert" role="group" aria-label="插入内容">
      <span class="toolbar-label">插入</span>
      <el-button v-for="item in mediaTools" :key="item.icon" text size="small" :disabled="!editor"
                 :aria-label="item.label" @mousedown.prevent @click="$emit(item.event, item.kind)">
        <EditorIcon :name="item.icon" /><span>{{ item.label }}</span>
      </el-button>
    </div>
    <button type="button" class="format-toggle" :aria-expanded="expanded" @mousedown.prevent @click="expanded = !expanded">
      {{ expanded ? '收起格式工具' : '文字与段落格式' }}
    </button>
    <div class="toolbar-row toolbar-format" :class="{ expanded }" role="group" aria-label="文字与段落格式">
      <div class="toolbar-group" role="group" aria-label="编辑历史">
        <el-button v-for="item in historyTools" :key="item.icon" text class="icon-button" :title="item.label" :aria-label="item.label"
                   :disabled="!editor || (item.command && (!editorState || !editor?.can()[item.command]()))" @mousedown.prevent
                   @click="item.command ? run(item.command) : $emit('clear-format')"><EditorIcon :name="item.icon" /></el-button>
      </div>
      <div class="toolbar-group" role="group" aria-label="文字样式">
        <el-select :model-value="heading" size="small" class="paragraph-style" aria-label="段落样式" :disabled="!editor" @change="setHeading">
          <el-option label="正文" :value="0" /><el-option v-for="n in 4" :key="n" :label="`标题${n}`" :value="n" />
        </el-select>
        <el-select :model-value="fontSize" size="small" class="font-size-select" placeholder="字号" aria-label="字号" :disabled="!editor" @change="setFontSize">
          <el-option v-for="size in fontSizes" :key="size" :label="`${size}px`" :value="String(size)" />
        </el-select>
        <el-button v-for="mark in marks" :key="mark.name" text class="icon-button" :title="mark.title" :aria-label="mark.title"
                   :aria-pressed="isActive(mark.name)" :disabled="!editor" @mousedown.prevent @click="run(mark.command)"><EditorIcon :name="mark.name" /></el-button>
        <el-popover v-for="field in ['color', 'background']" :key="field" trigger="click" :width="260" :disabled="!editor">
          <template #reference><el-button text class="icon-button" :disabled="!editor" :aria-label="field === 'color' ? '文字色' : '背景色'" :title="field === 'color' ? '文字色' : '背景色'" @mousedown.prevent>
            <EditorIcon :name="field" /><span class="dropdown-arrow">▾</span>
          </el-button></template>
          <div class="color-field"><span>{{ field === 'color' ? '文字色' : '背景色' }}</span>
            <el-color-picker :model-value="field === 'color' ? color : background" size="small" color-format="hex" :show-alpha="false" :predefine="palette" @change="field === 'color' ? setColor($event) : setBackground($event)" />
            <el-button size="small" link @click="field === 'color' ? clearColor() : clearBackground()">清除</el-button>
          </div>
        </el-popover>
      </div>
      <div class="toolbar-group" role="group" aria-label="段落格式">
        <el-button v-for="align in aligns" :key="align.value" text class="icon-button" :title="align.label" :aria-label="align.label"
                   :aria-pressed="isActive('paragraph', { textAlign: align.value }) || isActive('heading', { textAlign: align.value })"
                   :disabled="!editor" @mousedown.prevent @click="run('setTextAlign', align.value)"><EditorIcon :name="align.value" /></el-button>
        <el-button text class="icon-button" :disabled="!canIndent" :aria-pressed="indented" title="首行两字" aria-label="首行两字" @mousedown.prevent @click="toggleIndent"><EditorIcon name="indent" /></el-button>
        <el-select :model-value="lineHeight" class="line-height-select" size="small" placeholder="行距" aria-label="行距" :disabled="!editor" @change="setLineHeight">
          <template #prefix><EditorIcon name="lineHeight" /></template>
          <el-option v-for="height in lineHeights" :key="height" :label="`${height} 倍`" :value="height" />
        </el-select>
      </div>
      <div class="toolbar-group toolbar-group-last" role="group" aria-label="列表与插入">
        <el-button v-for="item in blockTools" :key="item.icon" text class="icon-button" :title="item.label" :aria-label="item.label"
                   :aria-pressed="item.active ? isActive(item.active) : undefined" :disabled="!editor" @mousedown.prevent @click="run(item.command)"><EditorIcon :name="item.icon" /></el-button>
        <el-popover v-model:visible="emojiOpen" trigger="click" :width="300" :disabled="!editor">
          <template #reference><el-button text class="icon-button" title="表情" aria-label="表情" :disabled="!editor" :aria-expanded="emojiOpen" @mousedown.prevent><EditorIcon name="emoji" /></el-button></template>
          <div class="emoji-heading">常用表情</div>
          <div class="emoji-grid" role="group" aria-label="选择表情">
            <button v-for="[emoji, label] in emojis" :key="emoji" type="button" :aria-label="label" :title="label" @mousedown.prevent @click="insertEmoji(emoji)">{{ emoji }}</button>
          </div>
        </el-popover>
      </div>
    </div>
  </div>
</template>

<script setup>
const expanded = ref(false)
import { computed, ref, shallowRef, watch } from 'vue'
import EditorIcon from './EditorIcon.vue'
import { COLOR_PALETTE as palette, toHexColor } from './colors.js'

const props = defineProps({ editor: { type: Object, default: null } })
defineEmits(['pick-media', 'page-break', 'request-link', 'clear-format'])

const mediaTools = [
  { icon: 'image', label: '图片', event: 'pick-media', kind: 'image' },
  { icon: 'video', label: '视频', event: 'pick-media', kind: 'video' },
  { icon: 'link', label: '链接', event: 'request-link' },
  { icon: 'page', label: '分页', event: 'page-break' }
]
const historyTools = [
  { icon: 'undo', label: '撤销', command: 'undo' },
  { icon: 'redo', label: '重做', command: 'redo' },
  { icon: 'clear', label: '清除格式' }
]
const blockTools = [
  { icon: 'bullet', label: '无序列表', active: 'bulletList', command: 'toggleBulletList' },
  { icon: 'ordered', label: '有序列表', active: 'orderedList', command: 'toggleOrderedList' },
  { icon: 'quote', label: '引用', active: 'blockquote', command: 'toggleBlockquote' },
  { icon: 'rule', label: '分割线', command: 'setHorizontalRule' }
]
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
const emojiOpen = ref(false)
const fontSizes = [12, 14, 15, 16, 17, 18, 20, 22, 24, 28, 32, 36]
const lineHeights = ['1', '1.5', '1.75', '2', '2.5', '3']
const emojis = [
  ['😀', '微笑'], ['😄', '开心'], ['😊', '愉快'], ['😉', '眨眼'], ['😍', '喜爱'], ['🥰', '幸福'],
  ['😂', '笑哭'], ['🤣', '大笑'], ['🤔', '思考'], ['😎', '酷'], ['😭', '大哭'], ['🥹', '感动'],
  ['😮', '惊讶'], ['😅', '汗颜'], ['🤗', '拥抱'], ['🤝', '握手'], ['👍', '赞'], ['👏', '鼓掌'],
  ['🙏', '感谢'], ['💪', '加油'], ['🎉', '庆祝'], ['🎊', '礼花'], ['❤️', '爱心'], ['🌹', '玫瑰'],
  ['🌞', '太阳'], ['🌻', '向日葵'], ['🍀', '幸运'], ['🎁', '礼物'], ['✅', '完成'], ['📢', '通知']
]
function insertEmoji(emoji) {
  if (!props.editor) return
  props.editor.chain().focus().insertContent({ type: 'text', text: emoji }).run()
  emojiOpen.value = false
}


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
  if (!props.editor || !fontSizes.includes(Number(value))) return
  props.editor.chain().focus().setFontSize(`${value}px`).run()
}
function setLineHeight(value) {
  if (!props.editor || !lineHeights.includes(value)) return
  props.editor.chain().focus().setLineHeight(value).run()
}
</script>

<style scoped>
.re-toolbar { position: sticky; top: var(--topbar-h); z-index: 2; background: var(--surface); border-bottom: 1px solid var(--line); }
.toolbar-row { display: flex; align-items: center; flex-wrap: wrap; gap: 4px; padding: 8px 12px; }
.toolbar-insert { border-bottom: 1px solid var(--line); }
.toolbar-label { color: var(--muted); font-size: 12px; margin-inline-end: 8px; }
.toolbar-format { background: var(--surface); gap: 8px; }
.toolbar-group { display: flex; align-items: center; flex-wrap: wrap; gap: 2px; padding-inline-end: 8px; border-inline-end: 1px solid var(--line); }
.toolbar-group-last { border: var(--border-none); padding: 0; }
.toolbar-row :deep(.el-button) { min-height: 32px; margin: 0; border-radius: 4px; padding: 0 7px; color: var(--muted); gap: 6px; }
.toolbar-row :deep(.el-button.is-disabled) { color: var(--muted); opacity: var(--opacity-disabled); }
.toolbar-row :deep(.el-button:not(.is-disabled):hover), .toolbar-row :deep(.el-button[aria-pressed="true"]) { background: var(--glass); color: var(--accent-text); }
.toolbar-row :deep(.el-select__wrapper) { min-height: 30px; padding-inline: 6px; border-radius: 4px; box-shadow: var(--shadow-none); background: transparent; }
.toolbar-row :deep(.el-select__placeholder) { color: var(--muted); }
.icon-button { width: 32px; }
.icon-button:has(.dropdown-arrow) { width: 44px; }
.dropdown-arrow { font-size: 10px; }
.paragraph-style { width: 76px; }
.font-size-select { width: 78px; }
.line-height-select { width: 108px; }
.color-field { display: flex; align-items: center; gap: 12px; font-size: 13px; }
.emoji-heading { margin-bottom: 10px; font-size: 13px; color: var(--muted); }
.emoji-grid { display: grid; grid-template-columns: repeat(6, 1fr); gap: 4px; }
.emoji-grid button { background: transparent; border: var(--border-none); border-radius: 4px; min-height: 38px; font-size: 24px; cursor: pointer; }
.emoji-grid button:hover, .emoji-grid button:focus-visible { background: var(--glass); outline: 2px solid var(--accent-text); }
@media (pointer: coarse) { .toolbar-row :deep(.el-button), .toolbar-row :deep(.el-select__wrapper), .emoji-grid button { min-height: var(--hit-min); } }
.format-toggle { display: none }
@container editor-canvas (max-width: 620px) {
  .format-toggle { display: block; cursor: pointer; width: 100%; background: var(--admin-tint); color: var(--accent-text); padding: 10px; font: inherit; border: var(--border-none); }
  .toolbar-format:not(.expanded) { display: none }
  .toolbar-format.expanded { max-height: 32dvh; overflow-y: auto }
  .toolbar-insert { padding: 6px; gap: 2px }
  .toolbar-insert .toolbar-label { display: none }
  .toolbar-insert :deep(.el-button) { padding: 0 6px }
}
</style>
