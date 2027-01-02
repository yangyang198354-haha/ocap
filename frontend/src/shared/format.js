import { PRIVACY_REQUIRED } from '../../../shared/privacy.mjs'

export function money(value) {
  if (value === null || value === undefined || value === '') return ''
  return String(value)
}

// 两位小数展示；无法转数字时原样返回
export function moneyText(value) {
  if (value === null || value === undefined || value === '') return ''
  const n = Number(value)
  return Number.isNaN(n) ? String(value) : n.toFixed(2)
}

export function datetime(value) {
  if (!value) return ''
  return String(value).replace('T', ' ').slice(0, 19)
}

export function formatDateTime(value) {
  if (!value) return ''
  return String(value).replace('T', ' ').slice(0, 16)
}

export function identityLabel(item) {
  return item?.identity || item?.identity_label || ''
}

const userMessages = {
  PRIVACY_CONSENT_REQUIRED: PRIVACY_REQUIRED,
  OWNER_NOT_MATCHED: '当前信息暂无法自动关联该房屋，请检查填写的信息或提交证明材料。',
  MATCH_NOT_PENDING: '暂无待确认的房屋，请刷新后查看。',
  PROOF_REQUIRED: '请提交房屋证明材料',
  APPEAL_PENDING: '该房屋已有待审核的关联申请',
  INVALID_PREVIOUS_RECORD: '原申请记录不可用于重新提交'
}

export function errorText(err) {
  if (!err) return ''
  if (Object.hasOwn(userMessages, err.code)) return userMessages[err.code]
  return err.details?.retry_after ? `${err.message}（${err.details.retry_after} 秒后重试）` : err.message
}
