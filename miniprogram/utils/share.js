import { committeeTopicTitle } from '../../shared/portal-titles.mjs'

const home = '/pages/index/index'
const sections = ['info', 'resolutions', 'polls']

export function validShareId(id) {
  return /^[1-9]\d*$/.test(String(id)) && Number.isSafeInteger(Number(id))
}

// 登录、完善资料只传递白名单内的栏目和编号，不接受任意回跳地址。
export function shareDestination(nextPage) {
  const pages = typeof getCurrentPages === 'function' ? getCurrentPages() : []
  const page = pages[pages.length - 1]
  const options = page?.options || page?.$page?.options || {}
  const invite = options.invite || (page?.route === 'pages/invite/index' && options.scene)
  if (/^[a-f0-9]{32}$/.test(invite)) {
    return (nextPage || '/pages/invite/index') + '?invite=' + invite
  }
  const section = nextPage === '/pages/login/index'
    ? sections.find(key => page?.route === `pages/${key}/detail`)
    : options.shareSection
  if (!sections.includes(section) || !validShareId(options.id)) return nextPage || home
  return nextPage ? `${nextPage}?shareSection=${section}&id=${options.id}` : `/pages/${section}/detail?id=${options.id}`
}

export function shareTarget(section, row) {
  if (section === 'home') return { title: '赛博红枫', path: home, query: '' }
  if (!sections.includes(section) || !validShareId(row?.id)) return null
  let title = '社区资讯'
  if (section === 'resolutions') {
    // 对齐后端 resolutions.services.is_publicly_visible
    if (!['APPROVED', 'REJECTED'].includes(row.status) &&
        !(row.status === 'PENDING' && row.approval_mode === 'HALF_MAJORITY')) return null
    title = committeeTopicTitle(row)
  }
  if (section === 'polls') {
    if (!['SURVEY', 'REP_VOTE'].includes(row.kind)) return null
    if (row.status === 'CLOSED' && row.kind === 'REP_VOTE') title = '业主代表表决结果'
    else if (row.status === 'OPEN') title = row.kind === 'REP_VOTE' ? '业主代表表决' : '意见收集'
    else return null
  }
  const query = `id=${row.id}`
  return { title: `赛博红枫 · ${title}`, path: `/pages/${section}/detail?${query}`, query }
}
