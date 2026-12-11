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

it('shows expert contract and prompt identity without raw internal result JSON',()=>{
  const wrapper=mount(Audit,{props:{audits:[{attempt:1,operations:[{id:'expert-2',kind:'operation',name:'delegate',
    prompt_version:'cyber-contract-1:legal',prompt_hash:'b'.repeat(64),claim_count:2,gap_count:1,
    contract_hash:'c'.repeat(64),evidence_input_hash:'d'.repeat(64)}],sql:{groups:[]},decisions:[]}]}})
  expect(wrapper.text()).toContain('已绑定来源的主张 2 项')
  expect(wrapper.text()).toContain('证据缺口 1 项')
  expect(wrapper.text()).toContain('cyber-contract-1:legal')
  expect(wrapper.text()).toContain('d'.repeat(64))
  wrapper.unmount()
})
