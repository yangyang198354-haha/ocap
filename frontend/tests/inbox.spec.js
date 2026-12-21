import { describe, it, expect, vi } from 'vitest'
import { buildInbox, committeeInbox } from '../../shared/inbox.mjs'

const now = Date.parse('2026-03-01T10:00:00+08:00')
const deadline = '2026-03-01T18:00:00+08:00'
const vote = { id: 21, kind: 'REP_VOTE', status: 'OPEN', can_respond: true, responded: false, deadline }

describe('两端共用的个人待办', () => {
  it('以本人参与状态和截止时间筛选，排除重复、未邀请、状态未知和已办理记录', () => {
    const polls = [vote, vote, { ...vote, id: 22, responded: true }, { ...vote, id: 23, can_respond: false },
      { ...vote, id: 24, responded: undefined }, { ...vote, id: 25, status: 'CLOSED' },
      { ...vote, id: 26, kind: 'SURVEY' }, { ...vote, id: 27, deadline: '2025-01-01' }]
    const box = buildInbox({ polls, now, representative: true })
    expect(box.list.map(x => x.key)).toEqual(['vote:21', 'survey:26'])
    expect(box.list[1].mini).toBe('/pages/polls/detail?id=26')
    expect(buildInbox({ polls, now }).total).toBe(1)
    expect(buildInbox({ polls, now: Date.parse(deadline), representative: true }).total).toBe(0)
  })

  it('指定审批只计一次，半数表决优先，核销只取未关联项，同住人合并展示但保留条数', () => {
    const task = { subject_type: 'resolution', instance_id: 8, subject_id: 1 }
    const ballot = { id: 2, status: 'PENDING', approval_mode: 'HALF_MAJORITY', can_handle: true, vote_deadline: deadline }
    const advance = { id: 4, type: 'ADVANCE', status: 'APPROVED' }
    const box = buildInbox({ now, committee: true, reviews: 3,
      tasks: [task, { ...task, instance_id: 9, subject_id: 2 }],
      resolutions: [ballot, { ...ballot, id: 1, approval_mode: 'DESIGNATED' }, { ...ballot, id: 3, can_handle: false }],
      advances: [advance, { ...advance, id: 5, settlement_id: 3 }] })
    expect(box.total).toBe(6)
    expect(box.list).toHaveLength(4)
    expect(box.list[0]).toMatchObject({ urgent: true, web: '/resolutions/2' })
    expect(box.list.map(x => x.web)).toContain('/claims?action=settle&id=4')
    expect(box.list.map(x => x.mini)).toContain('/pages/claims/index?advance=4')
    expect(box.groups.find(x => x.key === 'review').count).toBe(3)
  })

  it('翻页取齐审批且一个来源出错不影响其他来源', async () => {
    const api = {
      tasks: vi.fn(async ({ page }) => ({ count: 2, results: [{ instance_id: page }] })),
      resolutions: async () => { throw new Error('暂不可用') },
      claims: async () => []
    }
    const data = await committeeInbox(api)
    expect(data.failed).toBe(true)
    expect(api.tasks).toHaveBeenCalledTimes(2)
    expect(buildInbox({ ...data, committee: true }).total).toBe(2)
  })
})
