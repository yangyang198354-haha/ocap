import {expect,it} from 'vitest'
import {mount} from '@vue/test-utils'
import Audit from '../src/admin/CyberExecutionAudit.vue'

it('distinguishes publication signature and unobserved service in expert audit',()=>{
  const date_facts=[
    {post_id:73,role:'publication',status:'observed',date:'2026-02-02',media_ids:[]},
    {post_id:73,role:'signature',status:'observed',date:'2026-01-31',media_ids:['image-id']},
    {post_id:73,role:'delivery',status:'not_observed',date:null,media_ids:[]}]
  const wrapper=mount(Audit,{props:{audits:[{attempt:1,operations:[{id:'expert-1',kind:'operation',name:'delegate',
    date_facts,evidence_input_hash:'a'.repeat(64)}],sql:{groups:[]},decisions:[]}]}})
  const dates=wrapper.get('[aria-label="日期证据传递"]').text()
  expect(dates).toContain('专家收到的日期证据')
  expect(dates).toContain('公告发布日期（北京时间）')
  expect(dates).toContain('2026-02-02')
  expect(dates).toContain('决定落款日期（OCR）')
  expect(dates).toContain('2026-01-31')
  expect(dates).toContain('送达日期')
  expect(dates).toContain('该材料未见，不能确认')
  expect(dates).toContain('a'.repeat(64))
  wrapper.unmount()
})
