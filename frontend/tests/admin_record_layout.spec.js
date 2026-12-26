import { afterEach, describe, expect, it, vi } from 'vitest'
import { vRecords, recordCell, recordField } from '@/admin/components/recordLayout'

describe('管理端表格随可用宽度切换', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('侧栏拖动时重排同一张表，隐藏期间保持布局，卸载停止观察', () => {
    const table = document.createElement('div')
    let resize
    const disconnect = vi.fn()
    vi.stubGlobal('ResizeObserver', class {
      constructor(callback) { resize = width => callback([{ contentRect: { width } }]) }
      observe(node) { expect(node).toBe(table) }
      disconnect = disconnect
    })
    vRecords.mounted(table, { value: 980 })
    resize(980)
    expect(table.hasAttribute('data-record-cards')).toBe(false)
    resize(979)
    table.className = 'el-table el-table--scrollable-x'
    expect(table.hasAttribute('data-record-cards')).toBe(true)
    resize(0)
    expect(table.hasAttribute('data-record-cards')).toBe(true)
    resize(1100)
    expect(table.hasAttribute('data-record-cards')).toBe(false)
    vRecords.unmounted(table)
    expect(disconnect).toHaveBeenCalledOnce()
  })

  it('卡片采用表头字段名，长字段和操作独占一行', () => {
    const cell = label => ({ column: { label } })
    expect(recordCell(cell('房号'))['--record-label']).toBe('"房号"')
    expect(recordField(cell('房号'))).toBe('')
    expect(recordField(cell('问题 / 会话'))).toBe('record-wide')
    expect(recordField(cell('操作'))).toBe('record-actions')
  })
})
