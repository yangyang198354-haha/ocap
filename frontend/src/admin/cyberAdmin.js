export const kindLabels = { GENERAL: '小区资料', CASE: '案件材料', LAW: '法律法规' }
export const stateLabels = { QUEUED: '排队中', RUNNING: '处理中', COMPLETE: '已生成', READY: '可检索', FAILED: '失败', CANCELLED: '已取消', DISCONNECTED: '传输中断', DELETE_PENDING: '待完成删除', DELETED: '已删除' }
export const riskLabels = { SUSPECTED: '疑似风险（推断）', NO_SIGNAL: '未发现信号（推断）', QUEUED: '待分析', RUNNING: '分析中', FAILED: '分析失败' }
export const reviewLabels = { CONFIRMED: '确认疑似记录', FALSE_POSITIVE: '纠正为误报', UNCERTAIN: '无法确认' }
export const stateType = state => ({ READY: 'success', COMPLETE: 'success', FAILED: 'danger', DELETE_PENDING: 'warning', QUEUED: 'warning' }[state] || 'info')
export const answerText = row => (row?.sent_events || []).filter(event => event.type === 'delta').map(event => event.payload?.text || '').join('')

export const timingLabels = {
  queue_wait: '排队与启动', provider_dns: '模型域名解析', provider_headers: '等待模型响应头',
  provider_first_delta: '等待首个有效增量', provider_retry: '重试等待', db_query: '编排 SQL 执行',
  first_event: '首个生成片段就绪', stage_duration: '阶段耗时'
}
export function timingRows(record) {
  return (record?.trace || []).filter(row => Object.hasOwn(timingLabels, row.tool))
}
