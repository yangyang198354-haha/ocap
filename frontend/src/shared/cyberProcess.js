// MOD-463: safe execution facts, independent from answer content.
const labels = { route:'识别查询目的',plan:'安排查询任务',retrieve:'正在查找小区档案',expert:'主脑正在整理回应',fuse:'汇总证据',review:'审核答复',coordinator:'赛博',public:'公开事务专家',finance:'财务专家',community:'小区知识专家',case:'案件专家',legal:'法律专家',risk:'风险分析',RUNNING:'进行中',WAITING:'等待前序任务',PENDING:'待执行',COMPLETE:'已完成',SKIPPED:'已跳过',FAILED:'失败',CANCELLED:'已停止',NO_EVIDENCE:'证据不足',selfintro:'自我介绍',clarify:'澄清条件',rewrite:'改写答复',public_info:'公开通知',public_passage:'核对原文段落',resolutions:'决议',finance_accounts:'账户余额', finance_transactions:'公开流水', finance_categories:'收支分类', finance_statistics:'收支统计', finance_comparison:'同期对比', finance_ranking:'大额收支', finance_summary:'财务汇总',my_claims:'本人记录',community_knowledge:'小区资料',case_knowledge:'案件资料',legal_knowledge:'法律资料' }
export function createProcessState(requestId) { return {requestId,attempt:0,lastSeq:0,events:[],terminal:false,available:false} }
export function reduceProcess(state,event) {
  if(event.type==='process' && event.data?.request_id!==state.requestId)return state
  if (!Number.isInteger(event.seq) || event.seq<=state.lastSeq) return state
  const next={...state,lastSeq:event.seq}
  if (event.type!=='process') return {...next,terminal:state.terminal||['done','error'].includes(event.type)}
  const d=event.data
  if (!d || d.version!==1 || d.request_id!==state.requestId || !Number.isInteger(d.attempt) || d.attempt<state.attempt || state.terminal) return next
  if (!['request','stage','plan','task','tool','terminal'].includes(d.kind) || !labels[d.status]) return next
  const key=[d.attempt,d.kind,d.task_id||d.stage||'request'].join(':')
  const title=[labels[d.expert],labels[d.skill],labels[d.stage],labels[d.status]].filter(Boolean).join(' · ')
  const row={key,title:(d.task_id?'伙伴分头查找 · ':'')+title+(d.depends_on?.length?' · 等待 '+d.depends_on.join('、'):'')+(d.truncated===true?' · 部分过程详情已省略':''),elapsed_ms:Number.isInteger(d.elapsed_ms)?d.elapsed_ms:0,status:d.status}
  const events=d.attempt>state.attempt?[]:[...state.events]
  const index=events.findIndex(e=>e.key===key)
  if(index<0)events.push(row);else events[index]=row
  return {...next,attempt:d.attempt,events:events.slice(-128),available:true,terminal:d.kind==='terminal'}
}
export function restoreProcess(snapshot,requestId) {
  let state=createProcessState(requestId)
  for (const event of snapshot?.events||[])state=reduceProcess(state,event)
  return {...state,lastSeq:snapshot?.last_seq||state.lastSeq,terminal:state.terminal||['COMPLETE','FAILED','CANCELLED','DISCONNECTED'].includes(snapshot?.state)}
}
