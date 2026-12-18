export const kindLabels = { GENERAL: '小区资料', CASE: '案件材料', LAW: '法律法规' }
export const stateLabels = { QUEUED: '排队中', RUNNING: '处理中', COMPLETE: '已生成', READY: '可检索', FAILED: '失败', CANCELLED: '已取消', DISCONNECTED: '传输中断', DELETE_PENDING: '待完成删除', DELETED: '已删除' }
export const riskLabels = { SUSPECTED: '疑似风险（推断）', NO_SIGNAL: '未发现信号（推断）', QUEUED: '待分析', RUNNING: '分析中', FAILED: '分析失败' }
export const reviewLabels = { CONFIRMED: '确认疑似记录', FALSE_POSITIVE: '纠正为误报', UNCERTAIN: '无法确认' }
export const stateType = state => ({ READY: 'success', COMPLETE: 'success', FAILED: 'danger', DELETE_PENDING: 'warning', QUEUED: 'warning' }[state] || 'info')
export const answerText = row => (row?.sent_events || []).filter(event => event.type === 'delta').map(event => event.payload?.text || '').join('')

// MOD-469 / IFC-485：文件夹树扁平化与下拉选项（纯函数，供知识库管理页复用）
export function flattenFolders(nodes, depth = 0) {
  const result = []
  for (const node of nodes || []) {
    const label = `${'　'.repeat(depth)}${node.name}`
    result.push({ id: node.id, name: node.name, parent_id: node.parent_id, version: node.version, depth, label })
    if (Array.isArray(node.children) && node.children.length) result.push(...flattenFolders(node.children, depth + 1))
  }
  return result
}

export function folderOptions(nodes) {
  return [{ id: null, label: '根目录/未分类' }, ...flattenFolders(nodes).map(({ id, label }) => ({ id, label }))]
}

export function findFolder(nodes, id) {
  for (const node of nodes || []) {
    if (node.id === id) return node
    const found = findFolder(node.children, id)
    if (found) return found
  }
  return null
}

export function detailSummary(detail) {
  if (!detail || typeof detail !== 'object') return ''
  if (typeof detail.name === 'string' && detail.name) return detail.name
  if (typeof detail.title === 'string' && detail.title) return detail.title
  if (!Object.keys(detail).length) return ''
  try { return JSON.stringify(detail) } catch { return '' }
}

export const timingLabels = {
  queue_wait: '排队与启动', provider_dns: '模型域名解析', provider_headers: '等待模型响应头',
  provider_first_delta: '等待首个有效增量', provider_retry: '重试等待', db_query: '编排 SQL 执行',
  first_event: '首个生成片段就绪', stage_duration: '阶段耗时'
}
export function timingRows(record) {
  return (record?.trace || []).filter(row => Object.hasOwn(timingLabels, row.tool))
}
