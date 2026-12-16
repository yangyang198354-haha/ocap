import { mount } from '@vue/test-utils'
import { expect, it } from 'vitest'
import ExecutionAudit from '../src/admin/CyberExecutionAudit.vue'

it('distinguishes answer and completion delivery from progress events', () => {
  const wrapper = mount(ExecutionAudit, { props: { delivery: { draft: 312, delta: 720, done: 840 } } })
  expect(wrapper.text()).toContain('草稿首字 312.0 ms · 正文首字 720.0 ms · 完成 840.0 ms')
})

it('marks missing historical data instead of inventing zero or a coordinator', () => {
  const wrapper = mount(ExecutionAudit, { props: {} })
  expect(wrapper.text()).toContain('未记录')
  expect(wrapper.text()).not.toContain('0.0 ms')
})

it('shows Beijing time, actual actors, independent timings and query / SQL meanings', () => {
  const audit = { attempt: 2, started_at: '2026-12-10T01:00:00.123Z', ended_at: '2026-12-10T01:00:02.123Z', queue_ms: 100, execution_ms: 2000, total_ms: 2100, first_event_ms: null, final_answer_ms: 2000,
    operations: [{ id: 's1', kind: 'stage', stage: 'retrieve', actor: 'tool', started_at: '2026-12-10T01:00:00.123Z', ended_at: '2026-12-10T01:00:00.143Z', elapsed_ms: 20, offset_ms: 1500, status: 'COMPLETE' },
      { id: 'q1', kind: 'query', name: 'knowledge_search', stage: 'retrieve', actor: 'tool', task_id: 't1', source: 'LAW', method: 'database_and_application_similarity', candidate_count: 70, returned_count: 3, limit: 5, status: 'COMPLETE', references: [{ document_id: 13, revision: 1, locator: 'body', article: '第六十九条', excerpt_hash: 'abc123', chunk_ids: [1, 2] }] },
      { id: 'm1', kind: 'external_request', name: 'provider_request', stage: 'expert', actor: 'legal', dispatched: true, model: 'test-model', provider: 'LLM', task_id: 't1', status: 'FAILED' },
      { id: 'p1', kind: 'query', name: 'business_query', stage: 'retrieve', source: 'public_info', method: 'body_ocr_relevance', ocr_image_count: 2, references: [{ post_id: 73, evidence_hash: 'evidence123', images: [{ media_id: 'order-image-id', sha256: 'image-sha', text_hash: 'ocr-sha' }] }] }],
    decisions: [{ stage: 'fuse', code: 'synthesis_not_needed' }, {stage:'expert',code:'react_decision',round:1,gaps:['current_status'],added_tasks:['t4'],digest:'plan-hash'}], sql: { count: 15, elapsed_ms: 10, groups: [{ stage: 'retrieve', task_id: 't1', purpose: 'source_validation', count: 15, failures: 1, batch_count: 0, elapsed_ms: 10, average_ms: .67, max_ms: 2, location: 'apps/cyber/skills.py:100:validate_sources', fingerprint: 'abc', tables: ['cyber_document'] }] } }
  const wrapper = mount(ExecutionAudit, { props: { audits: [audit] } })
  const text = wrapper.text()
  expect(text).toContain('09:00:00.123')
  expect(text).toContain('数据查询 retrieve')
  expect(text).toContain('距启动 1500.0 ms')
  expect(text).toContain('候选 70 · 返回 3')
  expect(text).toContain('数据库读取＋应用内相似度计算')
  expect(text).toContain('法律专家')
  expect(text).toContain('test-model')
  expect(text).toContain('无需模型综合')
  expect(text).toContain('来源校验')
  expect(text).toContain('第六十九条')
  expect(text).toContain('abc123')
  expect(text).toContain('公告 #73')
  expect(text).toContain('已引用 OCR 图片 2 张')
  expect(text).toContain('order-image-id')
  expect(text).toContain('ocr-sha')
  expect(text).toContain('证据缺口检查与补充规划')
  expect(text).toContain('追加任务 t4')
  expect(text).toContain('未记录')
})
