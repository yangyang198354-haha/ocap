export const POLLS_TITLE = '意见收集'
export const RESIDENT_REVIEW_TITLE = '待我确认的同住人申请'

// 首页和分享卡脱离详情展示，明确区分议题状态与代表表决结果。
export function committeeTopicTitle(row, now = Date.now()) {
  const topic = '业委会议题'
  if (row.status === 'REJECTED') return topic + ' · 未通过'
  if (row.status === 'APPROVED') return topic + ' · 已通过'
  if (row.status !== 'PENDING') return topic
  if (row.approval_mode !== 'HALF_MAJORITY') return topic + ' · 审批中'
  return topic + (row.deadline_passed || Date.parse(row.vote_deadline) <= now
    ? ' · 结果统计中' : ' · 表决中')
}
