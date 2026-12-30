import { describe, expect, it } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { byText, mountPage, requests, respondWith } from './helpers'
import { triggerPageHook } from './stubs/uni-app'
import { useMobileList } from '@/utils/mobileList'
import { useThemeStore } from '@/store/theme'
import Reports from '../pages/reports/index.vue'
import Overview from '../pages/reports/overview.vue'
import Polls from '../pages/polls/index.vue'
import Detail from '../pages/polls/detail.vue'
import Phone from '../pages/phone/index.vue'
import Email from '../pages/email/index.vue'

const me = { profile:{ id:7, phone:null, email:'a@example.com' }, identities:{labels:['产权业主'],units:[]} }
const payment = { id:23, occurred_on:'2026-11-21', summary:'楼道灯维修', direction:'EXPENSE', amount:'31.40' }
const accounts = { total_balance:'1200.30', as_of:'2026-12-18', accounts:[
  {id:11, name:'基本户', balance:'900.10', month_income:'0.10', month_expense:'0', recent_entries:[payment]},
  {id:12, name:'收益户', balance:'300.20', month_income:'0.20', month_expense:'0', recent_entries:[]}
] }
async function tap(wrapper,selector,label) {
  await byText(wrapper,selector,label).trigger('click')
  await flushPromises()
}
describe('财务公开与意见收集 · 移动端',()=>{
  it('财务底栏首次只加载一次，下拉更新余额并保留金额隐藏状态', async () => {
    respondWith({'GET /me':me,'GET /ledger/accounts/summary':accounts,'GET /ledger/reports':{results:[]}})
    const {wrapper}=await mountPage(Overview)
    const loads=()=>requests().filter(r=>r.path==='/ledger/accounts/summary')
    expect(loads()).toHaveLength(1)
    await tap(wrapper,'.ui-inline','隐藏')
    await triggerPageHook('pullDownRefresh')
    await flushPromises()
    expect(loads()).toHaveLength(2)
    expect(wrapper.get('.funds').text()).not.toContain('1,200.30')
    await tap(wrapper,'.ui-inline','查看全部')
    expect(uni.navigateTo).toHaveBeenCalledWith({url:'/pages/reports/index?view=ledger&masked=1'})
  })
  it('金额按分汇总，隐藏余额后明细和下钻也保持隐藏',async()=>{
    respondWith({'GET /me':me,'GET /ledger/accounts/summary':accounts,'GET /ledger/reports':{results:[]}})
    const {wrapper}=await mountPage(Reports)
    expect(wrapper.get('.funds').text()).toContain('¥1,200.30')
    expect(wrapper.get('.current').text()).toContain('¥0.30')
    await tap(wrapper,'.ui-inline','隐藏')
    await tap(wrapper,'.movement','楼道灯维修')
    expect(wrapper.text()).not.toContain('¥')
    expect(wrapper.get('[role="dialog"]').text()).toContain('用途／事由')
    await wrapper.get('.ui-close').trigger('click')
    await tap(wrapper,'.ui-inline','查看全部')
    expect(uni.navigateTo).toHaveBeenCalledWith({url:'/pages/reports/index?view=ledger&masked=1'})
  })
  it('全部流水按账号、月份、方向重新请求，触底只加一页，刷新清除旧结果',async()=>{
    respondWith({'GET /me':me,'GET /ledger/accounts/summary':accounts,
      'GET /ledger/entries':({page})=>({count:2,net:'-62.80',results:[{...payment,id:page}]})})
    const {wrapper}=await mountPage(Reports,{query:{view:'ledger',account_id:'11'}})
    await wrapper.get('picker').trigger('change',{detail:{value:'2026-11'}})
    await tap(wrapper,'button','支出')
    await Promise.all([triggerPageHook('reachBottom'),triggerPageHook('reachBottom')])
    const pages=()=>requests().filter(r=>r.path==='/ledger/entries')
    expect(pages().at(-1).data).toMatchObject({page:2,direction:'EXPENSE',month:'2026-11',account_id:11})
    expect(pages().filter(r=>r.data.page===2)).toHaveLength(1)
    expect(wrapper.findAll('.movement')).toHaveLength(2)
    expect(wrapper.text()).toContain('2 笔 · 净额 ¥-62.80')
    await triggerPageHook('pullDownRefresh')
    expect(uni.stopPullDownRefresh).toHaveBeenCalled()
    expect(wrapper.findAll('.movement')).toHaveLength(1)
    await tap(wrapper,'.ui-inline','清空筛选')
    expect(pages().at(-1).data).toEqual({page:1,page_size:20,account_id:11})
  })
  it('晚到的筛选响应不能覆盖金额，续页失败在原页重试',async()=>{
    let finish,failed=false
    const queue=useMobileList(({page})=>{
      if (!finish) return new Promise(resolve=>{finish=resolve})
      if (page===2 && !failed) { failed=true;throw new Error('网络异常') }
      return {net:'12.00',count:2,results:[{id:page}]}
    })
    const first=queue.reset()
    await queue.reset()
    finish({net:'99.00',results:[]})
    await first
    expect(queue.meta.value.net).toBe('12.00')
    await queue.next()
    expect(queue.error.value).toBe('网络异常')
    expect(queue.items.value).toEqual([{id:1}])
    await queue.retry()
    expect(queue.items.value).toEqual([{id:1},{id:2}])
  })
  it('成员生成历史报表需要选择周期并确认，按全部账户汇总',async()=>{
    respondWith({'GET /me':{...me,identities:{...me.identities,committee:{position:'MEMBER'}}},
      'GET /ledger/accounts/summary':accounts,'GET /ledger/reports':{results:[]},'POST /ledger/reports/generate':{}})
    const {wrapper}=await mountPage(Reports,{query:{account_id:'11'}})
    await tap(wrapper,'.ui-inline','管理')
    await tap(wrapper,'button','重新生成')
    await tap(wrapper,'button','年度')
    await wrapper.get('picker').trigger('change',{detail:{value:'2020'}})
    await tap(wrapper,'button','下一步')
    expect(requests().some(r=>r.method==='POST')).toBe(false)
    await tap(wrapper,'button','确认生成')
    expect(requests().find(r=>r.method==='POST').data).toEqual({period_type:'YEAR',year:2020})
  })
  it.each(['SURVEY', 'REP_VOTE'])('从 %s 进入，横幅跟随主题与标签切换',async kind=>{
    respondWith({'GET /me':me,'GET /polls':{count:0,results:[]}})
    const {wrapper,pinia}=await mountPage(Polls,{query:{kind}})
    const theme=useThemeStore(pinia)
    const check=async key=>{
      for (const name of ['neon','bento','terminal']) {
        theme.current=name
        await flushPromises()
        expect(wrapper.get('.finance-scene').attributes('src')).toBe('/static/me/'+name+'.jpg')
        expect(wrapper.get('.finance-art').attributes('src')).toBe('/static/dashboard/'+name+'-'+key+'.svg')
      }
    }
    const rep=kind==='REP_VOTE'
    await check(rep?'vote':'survey')
    await tap(wrapper,'button',rep?'意见收集':'业主代表表决')
    await check(rep?'survey':'vote')
  })
  it('本人待填、已提交和仅查看分别展示，不发起逐条查询',async()=>{
    const poll={kind:'SURVEY',status:'OPEN',deadline:'2099-12-12',question_count:3}
    respondWith({'GET /me':me,'GET /polls':{pending_count:1,count:3,results:[
      {...poll,id:1,can_respond:true},{...poll,id:2,responded:true},{...poll,id:3}]}})
    const {wrapper}=await mountPage(Polls)
    expect(wrapper.findAll('.poll-item .wb-tag').map(a=>a.text())).toEqual(['待填写','已提交','仅查看'])
    expect(requests().filter(r=>r.path.startsWith('/polls'))).toHaveLength(1)
    await tap(wrapper,'button','业主代表表决')
    expect(requests().at(-1).data).toMatchObject({kind:'REP_VOTE',mobile:1,status:'OPEN',page:1})
  })
  it('提交失败保留内容，重试成功后锁定，截止前不拉取汇总',async()=>{
    const poll={id:1,status:'OPEN',can_respond:true,title:'调查',questions:[{id:1,title:'改进建议',qtype:'TEXT',required:true}]}
    respondWith({'GET /polls/1':poll})
    const {wrapper}=await mountPage(Detail,{query:{id:1}})
    await wrapper.get('textarea').trigger('input',{detail:{value:'建议改善照明'}})
    await tap(wrapper,'button','提交答卷')
    await tap(wrapper,'button','确认提交')
    expect(wrapper.get('[role="dialog"]').text()).toContain('建议改善照明')
    respondWith({'POST /polls/1/responses':{}})
    await tap(wrapper,'button','重新提交')
    expect(requests().at(-1).data.answers).toEqual([{question_id:1,value:'建议改善照明'}])
    expect(wrapper.get('textarea').element.disabled).toBe(true)
    expect(requests().some(r=>r.path.endsWith('/result'))).toBe(false)
  })
  it('绑定手机发码成功后防连点，验证码保留前导零',async()=>{
    respondWith({'GET /me':me,'POST /me/codes':{resend_after:30},'POST /me/phone/bind':{merged:false}})
    const {wrapper}=await mountPage(Phone)
    await wrapper.get('input[placeholder="手机号"]').setValue('13900000000')
    await tap(wrapper,'button','发送验证码')
    expect(byText(wrapper,'button','秒后重发').element.disabled).toBe(true)
    await wrapper.get('input[placeholder="验证码"]').setValue('001234')
    await tap(wrapper,'button','绑定')
    expect(requests().find(r=>r.path==='/me/phone/bind').data.code).toBe('001234')
    wrapper.unmount()
  })
  it('邮箱编辑后须先保存，避免向旧地址发码',async()=>{
    respondWith({'GET /me':me})
    const {wrapper}=await mountPage(Email)
    await wrapper.get('input[placeholder="邮箱"]').setValue('other@example.com')
    expect(byText(wrapper,'button','发送验证码')).toBeUndefined()
    expect(byText(wrapper,'button','保存邮箱')).toBeTruthy()
    expect(requests().some(r=>r.path==='/me/codes')).toBe(false)
  })
})
