import { stateLabels } from './cyberAdmin'

export const experts = { GENERAL: '小区规则专家', CASE: '案件专家', LAW: '法律专家' }
export const ready = row => row.state === 'READY' && row.active !== false && (!row.validity || row.validity === 'CURRENT')
export function status(row) {
  if (row.state === 'READY' && row.active === false) return '已暂停'
  if (row.state === 'READY' && row.validity === 'EXPIRED') return '已失效'
  if (row.state === 'READY' && row.validity === 'FUTURE') return '未生效'
  if (row.state === 'TRASHED') return '已移除'
  return stateLabels[row.state] || row.state
}
export function indexFolders(nodes) {
  const map = new Map()
  function visit(list, trail) {
    for (const node of list) {
      const path = [...trail, node]
      map.set(node.id, path)
      visit(node.children || [], path)
    }
  }
  visit(nodes, [])
  return map
}

// Historic folders were shared. Project them into each occupied library without
// changing IDs, paths or document access. Empty legacy paths stay discoverable.
export function project(nodes, overview, scope, filter = '') {
  const counts = new Map(), occupied = new Set()
  for (const row of overview?.groups || []) {
    occupied.add(row.folder_id)
    if (!scope || row.kind === scope) counts.set(row.folder_id, (counts.get(row.folder_id) || 0) + row.total)
  }
  function walk(list) {
    return list.flatMap(node => {
      const fixed = overview?.scopes[node.id]
      if (scope && fixed && fixed !== scope) return []
      const children = walk(node.children || [])
      const direct = overview ? counts.get(node.id) || 0 : node.document_count
      const total = direct + children.reduce((n, child) => n + child.total, 0)
      if (scope && !fixed && !children.length && !total && (occupied.has(node.id) || node.children?.length)) return []
      return [{ ...node, total, children }]
    })
  }
  function search(list) {
    return list.flatMap(node => {
      if (node.name.toLowerCase().includes(filter.trim().toLowerCase())) return [node]
      const children = search(node.children)
      return children.length ? [{ ...node, children }] : []
    })
  }
  return search(walk(nodes))
}
