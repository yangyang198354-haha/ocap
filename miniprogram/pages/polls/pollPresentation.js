export const scopeLabel = p => p.kind==='REP_VOTE' ? '受邀业主代表' :
  p.survey_scope==='OWNERS_ONLY' ? '产权业主' : '产权业主和同住人'
export const names = { AGREE_OPPOSE_ABSTAIN:'表态', SINGLE:'单选', MULTI:'多选', SCORE:'评分', TEXT:'文字建议' }
const votes = { AGREE:'同意', DISAGREE:'反对', ABSTAIN:'弃权' }
export function choices(q) {
  if (q.qtype==='AGREE_OPPOSE_ABSTAIN') return Object.keys(votes).map(value=>({value,label:votes[value]}))
  const values=q.qtype==='SCORE' ? ['1','2','3','4','5'] : q.options || []
  return values.map(value=>({value,label:value}))
}
export function answerText(q,value) {
  if (Array.isArray(value)) return value.join('、') || '未填写'
  if (q.qtype==='AGREE_OPPOSE_ABSTAIN') return votes[value] || '未填写'
  return value || '未填写'
}
