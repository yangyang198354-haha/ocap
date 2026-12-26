// Compare against the actual panel width, including sidebar resizing and nested dialogs.
// Keep one set of Element Plus slots so actions, selection and input state survive resizing.
const observers = new WeakMap()
export const vRecords = {
  mounted(table, { value }) {
    if (typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(([entry]) => {
      const width = entry.contentRect.width
      // Element Plus replaces the class list during relayout. Keep our state independent.
      if (width > 0) table.toggleAttribute('data-record-cards', width < value)
    })
    observer.observe(table)
    observers.set(table, observer)
  },
  unmounted(table) {
    observers.get(table)?.disconnect()
    observers.delete(table)
  }
}

export function recordCell({ column }) {
  return { '--record-label': JSON.stringify(column.label || '') }
}

export function recordField({ column }) {
  if (['操作', '审批过程'].includes(column.label)) return 'record-actions'
  if (['标题', '资料标题', '问题 / 会话', '说明', '详情', '参数', '值', '事由', '证明材料'].includes(column.label)) return 'record-wide'
  return ''
}

export const appealTone = { PENDING: 'warning', APPROVED: 'success', REJECTED: 'danger' }
