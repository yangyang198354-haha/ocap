import { inspirations, topics } from '../../shared/cyberInspirations.mjs'
export { inspirations, topics }

export const gates = {
  PHONE: ['绑定手机号', '绑定后即可继续申请住户认证。', '去绑定', '/pages/phone/index'],
  CERTIFY: ['完成住户认证', '绑定手机号并完成有效业主或同住人认证后，即可在赛博宇宙冥想。', '去认证', '/pages/units/index?view=auth'],
  OWNER_PENDING: ['认证审核中', '申请通过后即可在赛博宇宙冥想。', '查看申请', '/pages/units/index?view=records'],
  RESIDENT_PENDING: ['同住申请审核中', '申请通过后即可在赛博宇宙冥想。', '查看申请', '/pages/units/index?view=mine'],
  EXPIRED: ['登录已过期', '请重新登录后继续。', '重新登录', '/pages/login/index'],
  ERROR: ['暂时无法确认身份', '请检查网络，稍后再试。', '重新加载']
}

export function sourcePath(source) {
  const match = /^\/(info|resolutions)\/(\d+)$/.exec(source?.url || '')
  return match ? '/pages/' + match[1] + '/detail?id=' + match[2] : ''
}

export function reportId(source) {
  if (source?.kind !== 'finance_summary') return ''
  return /^biz:finance_summary:(\d+):/.exec(source.source_id)?.[1] || ''
}

export function sourceName(source) {
  if (source.title) return source.title
  const kinds = { finance_summary:'财务报表', my_claims:'本人报销记录', resolutions:'业委会决议', public_info:'公开资料' }
  return kinds[source.kind] || source.locator || '来源 ' + source.source_id
}

export function meditationGroups(items, search, now = new Date()) {
  const groups = ['今天', '昨天', '最近七天', '更早'].map(name => ({ name, rows: [] }))
  const day = date => Date.UTC(date.getFullYear(), date.getMonth(), date.getDate())
  for (const row of items) {
    if (!(row.title || '新的冥想').toLowerCase().includes(search.trim().toLowerCase())) continue
    const age = (day(now) - day(new Date(row.updated_at))) / 86400000
    groups[age <= 0 ? 0 : age === 1 ? 1 : age < 7 ? 2 : 3].rows.push(row)
  }
  return groups.filter(g => g.rows.length)
}

export function nextInspirations(round) {
  if (round.outcome === 'CLARIFY') {
    if (/时间|日期|月份|期间|年度|哪年/.test(round.text)) {
      return ['本月', '上个月', '今年'].map(period => ({ label: period, inquiry: round.inquiry + '（时间范围为' + period + '）' }))
    }
    return []
  }
  if (round.outcome !== 'ANSWERED') return []
  const index = /收益|收支|支出|财务/.test(round.inquiry) ? 1
    : /规约|法规|表决/.test(round.inquiry) ? 2 : /交接|退场|历史/.test(round.inquiry) ? 0 : -1
  const choices = index < 0 ? inspirations[0] : topics[index].inquiries
  return choices.filter(q => q !== round.inquiry).slice(0, 2).map(q => ({ label: q, inquiry: q }))
}

// Only bind references that exist on this response. All other text stays plain text.
export function responseBlocks(text, sources) {
  const lines = (text || '').split('\n')
  const blocks = []
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i]
    if (/^\s*\|.*\|\s*$/.test(line) && /^\s*\|(?:\s*:?-{2,}:?\s*\|)+\s*$/.test(lines[i+1] || '')) {
      const cells = row => row.trim().slice(1, -1).split('|').map(s => s.trim())
      const rows = [cells(line)]
      i++
      while (/^\s*\|.*\|\s*$/.test(lines[i+1] || '')) rows.push(cells(lines[++i]))
      blocks.push({ rows })
      continue
    }
    if (!line.trim()) continue
    const title = /^#{1,6}\s+/.test(line)
    const parts = line.replace(/^#{1,6}\s+/, '').replace(/^[-*]\s+/, '• ')
      .split(/(\[\d{1,3}\]|\*\*[^*]+\*\*)/).filter(Boolean).map(value => {
        const n = /^\[(\d+)\]$/.exec(value)
        if (n && sources?.[Number(n[1])-1]) return { value, refIndex: Number(n[1])-1 }
        return value.startsWith('**') && value.endsWith('**') ? { value: value.slice(2, -2), bold: true } : { value }
      })
    blocks.push({ parts, title })
  }
  return blocks
}
