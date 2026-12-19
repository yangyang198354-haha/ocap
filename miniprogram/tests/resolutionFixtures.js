export const participants = ['陈委员', '李委员', '王委员', '周委员', '刘委员'].map((name, i) => ({
  user_id: i + 2, display_name: name, voted_at: '2026-12-1' + (i + 1) + 'T10:30:00+08:00'
}))
export const resolution = {
  source: 'COMMITTEE', id: 1, revision: 2, title: '关于地下车库照明系统改造的决议',
  status: 'PENDING', approval_mode: 'HALF_MAJORITY', vote_deadline: new Date(Date.now() + 176400000).toISOString(),
  vote_counts: { agree: 4, disagree: 1, abstain: 0 }, participation: { voted: 5, expected: 7 },
  participant_preview: participants.slice(0, 3), initiator: { display_name: '张主任', id: 9 },
  content: '拟对地下车库公共照明进行分区改造，更换节能灯具。施工期间保留必要照明，分区施工时间提前公示。',
  rule: { base: 7, mode: 'ACTIVE', required: 4 }, created_at: '2026-12-10T09:00:00+08:00', can_vote: true
}
export const feed = {
  discovery: true, running_count: 1, todo_count: 1, count: 3, years: [2026, 2025], results: [
    { ...resolution },
    { id: 1, source: 'REPRESENTATIVE', title: '小区公共收益年度使用方案', status: 'CLOSED', response_count: 38, sort_at: '2026-12-09' },
    { ...resolution, id: 3, title: '关于增设非机动车停车位的决议', status: 'APPROVED', sort_at: '2026-12-05' }
  ]
}
