import { adminHttp, http } from './http'
import { IMPORT_REQUEST_TIMEOUT_MS } from '../admin/registryImport'
import { compressImage } from './imageCompression'

const get = (url, params) => http.get(url, { params })
const post = (url, data) => http.post(url, data)

export const cyberApi = {
  lab: () => adminHttp.get('/admin/cyber/knowledge/lab', { timeout: 60000 }),
  labAction: data => adminHttp.post('/admin/cyber/knowledge/lab', data, { timeout: 120000 }),
  labRun: id => adminHttp.get(`/admin/cyber/knowledge/lab/${id}`),
  govern: (id, data) => adminHttp.post(`/admin/cyber/documents/${id}/governance`, data, { timeout: 60000 }),
  sections: (id, params) => adminHttp.get(`/admin/cyber/documents/${id}/governance`, { params }),
  versions: id => adminHttp.get(`/admin/cyber/documents/${id}/history`),
  rollback: (id, data) => adminHttp.post(`/admin/cyber/documents/${id}/history`, data),
  inspect: after => adminHttp.get('/admin/cyber/knowledge/inspect', { params: { after }, timeout: 60000 }),
  overview: () => adminHttp.get('/admin/cyber/knowledge/overview'),
  tasks: (params) => adminHttp.get('/admin/cyber/knowledge/tasks', { params }),
  retrieve: (data) => adminHttp.post('/admin/cyber/knowledge/retrieve', data, { timeout: 65000 }),
  bulk: (data) => adminHttp.post('/admin/cyber/knowledge/bulk', data, { timeout: 60000 }),
  document: (id) => adminHttp.get(`/admin/cyber/documents/${id}`),
  original: (id, revision) => adminHttp.get(`/admin/cyber/documents/${id}/original/content`, { params: { revision }, responseType: 'blob', timeout: 60000 }),
  docText: (id, revision) => adminHttp.get(`/admin/cyber/documents/${id}/text/content`, { params: { revision } }),
  chunks: (id, params) => adminHttp.get(`/admin/cyber/documents/${id}/chunks/content`, { params }),
  meditations: (params) => get('/cyber/meditations', params),
  createMeditation: () => post('/cyber/meditations', {}),
  meditation: (id, params) => get(`/cyber/meditations/${id}`, params),
  capabilities: () => get('/cyber/capabilities'),
  connect: (data) => post('/cyber/inquiries', data),
  disconnect: (id) => post(`/cyber/inquiries/${id}/disconnect`, {}),
  transcribe: (data) => http.post('/cyber/transcriptions', data, { timeout: 45000 }),
  documents: (params) => adminHttp.get('/admin/cyber/documents', { params }),
  upload: (data) => adminHttp.post('/admin/cyber/documents', data),
  update: (id, data) => adminHttp.patch(`/admin/cyber/documents/${id}`, data),
  remove: (id, params) => adminHttp.delete(`/admin/cyber/documents/${id}`, { params }),
  folders: () => adminHttp.get('/admin/cyber/folders'),
  createFolder: (data) => adminHttp.post('/admin/cyber/folders', data),
  updateFolder: (id, data) => adminHttp.patch(`/admin/cyber/folders/${id}`, data),
  deleteFolder: (id, params) => adminHttp.delete(`/admin/cyber/folders/${id}`, { params }),
  renameDocument: (id, data) => adminHttp.post(`/admin/cyber/documents/${id}/rename`, data),
  moveDocument: (id, data) => adminHttp.post(`/admin/cyber/documents/${id}/move`, data),
  audits: (params) => adminHttp.get('/admin/cyber/audits', { params }),
  audit: (id) => adminHttp.get(`/admin/cyber/audits/${id}`),
  review: (id, data) => adminHttp.patch(`/admin/cyber/audits/${id}/review`, data),
  providerConfig: () => adminHttp.get('/admin/cyber/provider-config'),
  featureConfig: () => adminHttp.get('/admin/cyber/feature-config'),
  saveFeatureConfig: (enabled) => adminHttp.put('/admin/cyber/feature-config', { enabled }),
  saveProviderConfig: (data) => adminHttp.put('/admin/cyber/provider-config', data),
  checkProviderConfig: () => adminHttp.post('/admin/cyber/provider-config/check', {}, { timeout: 90000 }),
  restartCyber: (target) => adminHttp.post('/admin/cyber/provider-config/restart', { target }),
  servicesStatus: () => adminHttp.get('/admin/cyber/services/status')
}

export const authApi = {
  sendCode: (target, purpose, targetType = 'PHONE') =>
    post('/auth/codes', { target, purpose, target_type: targetType }),
  register: (phone, code, email, remember) => post('/auth/register', { phone, code, email, ...(remember == null ? {} : {remember_me:remember}) }),
  loginByCode: (phone, code, rememberMe) => post('/auth/login/code', { phone, code, remember_me: rememberMe }),
  loginByPassword: (identifier, password, rememberMe) =>
    post('/auth/login/password', { identifier, password, remember_me: rememberMe }),
  resetPassword: (email, code, password, confirmPassword) =>
    post('/auth/password/reset', { email, code, password, confirm_password: confirmPassword }),
  logout: () => post('/auth/logout', {}),
  wechatWebParams: () => get('/auth/wechat/web/params'),
  wechatExchange: (ticket) => post('/auth/wechat/web/exchange', { ticket })
}

export const meApi = {
  me: (params) => get('/me', params),
  // 我的房屋聚合（IFC-261）：汇总身份、各房屋身份、同住人名单、待审数量
  housing: () => get('/me/housing'),
  // 手机号匹配清册后的引导确认（IFC-332/333/334）：请求不带手机号与姓名，服务端按本人已验证手机号重算
  registryMatches: () => get('/me/registry-matches'),
  confirmRegistryMatches: (unitIds) => post('/me/registry-matches/confirm', { unit_ids: unitIds }),
  dismissRegistryMatches: () => post('/me/registry-matches/dismiss', {}),
  // 当前生效的规则限制（IFC-272）
  limits: () => get('/system/limits'),
  profile: () => get('/me/profile'),
  checkMapleId: maple_id => get('/me/maple-id', { maple_id }),
  updateMapleId: (maple_id, code) => http.put('/me/maple-id', { maple_id, code }),
  // 他人 profile 白名单（IFC-370 / ADR-147）：昵称、头像、身份、签名、可选实名
  userProfile: (userId) => get(`/users/${userId}/profile`),
  updateProfile: (data) => http.patch('/me/profile', data),
  // 界面风格偏好（IFC-142/143）：{ theme: string | null }
  theme: () => get('/me/theme'),
  setTheme: (theme) => http.put('/me/theme', { theme }),
  // data: { password, password_confirm, current_password? }，后端为 PUT
  setPassword: (data) => http.put('/me/password', data),
  sendCode: (purpose, target) => post('/me/codes', target ? { purpose, target } : { purpose }),
  verifyEmail: (code, email) => post('/me/email/verify', email ? { email, code } : { code }),
  // 绑定/换绑：后端遇到已属他人的手机号会合并账号，返回 { merged, token?, user? }（REQ-FUNC-026/028）
  bindPhone: (phone, code) => post('/me/phone/bind', { phone, code }),
  bindPhoneGuided: (phone, code, confirm_merge) => post('/me/phone/bind-guided', { phone, code, confirm_merge }),
  changePhone: (oldPhone, newPhone, oldCode, newCode) =>
    post('/me/phone/change', { old_phone: oldPhone, new_phone: newPhone, old_code: oldCode, new_code: newCode }),
  cancelAccount: (phone, code) => post('/me/cancel', { phone, code })
}

export const unitApi = {
  options: (params) => get('/units/options', params),
  certify: (unitId, name) => post('/certifications', { unit_id: unitId, name }),
  // data: { unit_id, owner_name, proof_ids: [附件 id 1~5 个] }，后端要求产权人名字与至少一份产权证明
  createAppeal: (data) => post('/appeals', data),
  // 一次提交（MOD-146 / IFC-363）：form 为 FormData，字段 unit_id、owner_name、files（可重复）；最多 5×10MB，故放宽超时
  submitAppeal: (form) => http.post('/appeals', form, { timeout: 120000 }),
  myAppeals: () => get('/appeals/mine'),
  // IFC-381：撤回待审申诉（仅本人、仅 PENDING）
  withdrawAppeal: (id) => post(`/appeals/${id}/withdraw`, {}),
  invite: (kind, unit_id, theme) => post('/invitations', { kind, unit_id, theme }),
  resolveInvite: (token) => post('/invitations/resolve', { token }),
  revokeInvite: (token) => post('/invitations/revoke', { token }),
  createResidentApplication: (data) => post('/resident-applications', data),
  myResidentApplications: () => get('/resident-applications/mine'),
  residentApplicationsToReview: () => get('/resident-applications/to-review'),
  // IFC-455/457：当前产权业主可见的已通过同住人申请
  approvedResidentApplications: () => get('/resident-applications/approved'),
  // IFC-386：撤回待审同住申请
  withdrawResidentApplication: (id) => post(`/resident-applications/${id}/withdraw`, {}),
  // options: { reject_reason?, note? }（IFC-388）
  decideResidentApplication: (id, decision, options = {}) => post(`/resident-applications/${id}/decision`, { decision, ...options }),
  removeResident: (unitId, userId) => http.delete(`/units/${unitId}/residents/${userId}`),
  leaveUnit: (unitId) => post(`/units/${unitId}/leave`, {})
}

export const approvalApi = {
  flows: (scope) => get('/approval/flows', scope ? { scope } : undefined),
  tasks: (scope, params) => get('/approval/tasks', scope || params ? { ...(scope ? { scope } : {}), ...params } : undefined),
  decide: (instanceId, action, comment, signature = {}) => post(`/approval/instances/${instanceId}/decision`, { action, comment, ...signature }),
  instance: (instanceId, options = {}) => (options.admin ? adminHttp : http).get(`/approval/instances/${instanceId}`),
  document: (id, offset = 0) => get(`/approval/instances/${id}`, { document: 1, offset }),
  signatureTemplate: () => get('/approval/signature-template'),
  saveSignatureTemplate: (drawing, expectedVersion) => http.put('/approval/signature-template', { drawing, expected_version: expectedVersion }),
  deleteSignatureTemplate: (expectedVersion) => http.delete('/approval/signature-template', { data: { expected_version: expectedVersion } }),
  pdf: (instanceId, options = {}) => (options.admin ? adminHttp : http).get(`/approval/instances/${instanceId}/pdf`, { responseType: 'blob', timeout: 120000 })
}

export const resolutionApi = {
  list: (scope = 'public', params = {}) => get('/resolutions', { scope, ...params }),
  create: (data) => post('/resolutions', data),
  detail: (id, params) => get(`/resolutions/${id}`, params),
  // 参与人列表（IFC-359），按页获取，不含表决选项
  participants: (id, params) => get(`/resolutions/${id}/participants`, params),
  withdraw: (id) => post(`/resolutions/${id}/withdraw`, {}),
  // 重新提交需带标题、正文、流程（半数以上参与者同意另需 vote_deadline），后端 _validate_submission
  resubmit: (id, data) => post(`/resolutions/${id}/resubmit`, data),
  vote: (id, choice, revision) => post(`/resolutions/${id}/votes`, { choice, ...(revision ? { revision } : {}) })
}

export const claimApi = {
  // 报销：{ amount, reason, occurred_on, invoice_ids, approval_flow_id }
  createReimbursement: (data) => post('/claims/reimbursements', data),
  // 备用金预借：{ amount, reason, expected_usage, expected_settle_on, approval_flow_id }
  createAdvance: (data) => post('/claims/advances', data),
  // 核销：{ advance_id, reimbursement_ids, reason, approval_flow_id }，差额为负即多退
  createSettlement: (data) => post('/claims/settlements', data),
  // scope=mine（我提交的）| todo（待我审批）；可带 type、status
  list: (params) => get('/claims', params),
  detail: (id) => get(`/claims/${id}`),
  withdraw: (id) => post(`/claims/${id}/withdraw`, {}),
  resubmit: (id, data) => post(`/claims/${id}/resubmit`, data)
}

export const categoryApi = {
  list: () => get('/ledger/categories'),
  adminList: () => adminHttp.get('/admin/ledger/categories'),
  create: (data) => adminHttp.post('/admin/ledger/categories', data),
  update: (id, data) => adminHttp.patch(`/admin/ledger/categories/${id}`, data)
}

function importBody(file, accountId, options) {
  const body = new FormData()
  body.append('file', file)
  if (accountId) body.append('account_id', accountId)
  if (options?.mapping) body.append('category_map', JSON.stringify(options.mapping))
  if (options?.previewId) body.append('preview_id', options.previewId)
  return body
}

export const incomeApi = {
  update: (id, data) => http.put(`/admin/income/sheets/${id}`, data),
  preview: (file, account, options) => http.post('/admin/income/sheets/preview', importBody(file, account, options)),
  // 收入表的录入/提交类接口路径带 /admin 前缀，但权限为业委会成员（普通用户令牌）
  adminList: (params) => get('/admin/income/sheets', params),
  // 逐条录入：{ records: [{ occurred_on, amount, category, source_note, remark }], voucher_ids, title }
  create: (data) => post('/admin/income/sheets', data),
  importFile: (file, accountId, options) => {
    const body = importBody(file, accountId, options)
    return http.post('/admin/income/sheets/import', body)
  },
  adminDetail: (id) => get(`/admin/income/sheets/${id}`),
  detail: (id) => get(`/income/sheets/${id}`),
  submit: (id, flowId) => post(`/admin/income/sheets/${id}/submit`, { approval_flow_id: flowId }),
  resubmit: (id, flowId) => post(`/admin/income/sheets/${id}/resubmit`, { approval_flow_id: flowId }),
  withdraw: (id) => post(`/admin/income/sheets/${id}/withdraw`, {}),
  voidSheet: (id) => post(`/admin/income/sheets/${id}/void`, {}),
  // 软删除：仅草稿/已撤回可删，仅提交人（区别于已生效的作废）
  deleteSheet: (id) => post(`/admin/income/sheets/${id}/delete`, {}),
  template: (fileType = 'xlsx') =>
    http.get('/admin/income/template', { params: { file_type: fileType }, responseType: 'blob' }),
  list: (params) => get('/income/sheets', params)
}

export const historicalExpenseApi = {
  template: (fileType = 'xlsx') =>
    http.get('/admin/ledger/historical-expenses/template', {
      params: { file_type: fileType }, responseType: 'blob'
    }),
  preview: (file, account, options) => http.post('/admin/ledger/historical-expenses/preview', importBody(file, account, options)),
  importFile: (file, { accountId, flowId, ...options } = {}) => {
    const body = importBody(file, accountId, options)
    if (flowId) body.append('approval_flow_id', flowId)
    return http.post('/admin/ledger/historical-expenses/import', body)
  },
  batches: (params) => http.get('/admin/ledger/historical-expenses/batches', { params }),
  batchDetail: (id) => http.get(`/admin/ledger/historical-expenses/batches/${id}`),
  voidBatch: (id, reason) =>
    http.post(`/admin/ledger/historical-expenses/batches/${id}/void`, { reason }),
  withdrawBatch: (id) =>
    http.post(`/admin/ledger/historical-expenses/batches/${id}/withdraw`, {})
}

export const ledgerApi = {
  entries: (params) => get('/ledger/entries', params),
  dashboard: (params) => get('/ledger/entries', { ...params, dashboard: 1 }),
  reports: (params) => get('/ledger/reports', params),
  // params 可含 account_id：报表详情的账户视角（IFC-413 / ADR-179）
  reportDetail: (id, accountId) =>
    get(`/ledger/reports/${id}`, accountId ? { account_id: accountId } : undefined),
  // 手动生成限业委会成员（普通用户令牌）：{ period_type: QUARTER|YEAR, year, quarter? }
  generate: (data) => post('/ledger/reports/generate', data)
}

// 账户余额与最近流水（IFC-409）；管理端账户 CRUD（IFC-410~412）
export const accountApi = {
  summary: (params) => get('/ledger/accounts/summary', params),
  adminList: (params) => adminHttp.get('/admin/ledger/accounts', { params }),
  create: (data) => adminHttp.post('/admin/ledger/accounts', data),
  update: (id, data) => adminHttp.patch(`/admin/ledger/accounts/${id}`, data)
}

export const pollApi = {
  list: (params) => get('/polls', params),
  create: (data) => post('/polls', data),
  detail: (id, params) => get(`/polls/${id}`, params),
  participants: (id, params) => get(`/polls/${id}/participants`, params),
  // answers: [{ question_id, value }]；多选题 value 为选项数组
  respond: (id, answers, unitId) => post(`/polls/${id}/responses`, { answers, ...(unitId ? { unit_id: unitId } : {}) }),
  result: (id) => get(`/polls/${id}/result`)
}

export const attachmentApi = {
  upload: async (file, purpose) => {
    const prepared = purpose === 'AVATAR' ? await compressImage(file, { profile: 'avatar' }) : file
    if (purpose === 'AVATAR' && prepared.size > 5 * 1024 * 1024) throw new Error('头像处理后仍超过 5 MB，请选择较小的图片')
    const body = new FormData()
    body.append('file', prepared)
    body.append('purpose', purpose)
    return http.post('/attachments', body)
  },
  // 头像等受保护附件：带令牌取 Blob（ADR-093）
  download: (id) => http.get(`/attachments/${id}/download`, { responseType: 'blob' })
}

const admin = {
  login: (username, password, remember = false) => adminHttp.post('/admin/auth/login', { username, password, remember_me: remember }),
  // 管理端风格偏好（IFC-251）：仅管理员令牌可读写
  theme: () => adminHttp.get('/admin/me/theme'),
  setTheme: (theme) => adminHttp.put('/admin/me/theme', { theme }),
  admins: () => adminHttp.get('/admin/admins'),
  createAdmin: (data) => adminHttp.post('/admin/admins', data),
  resetPassword: (id, password) => adminHttp.post(`/admin/admins/${id}/reset-password`, { password }),
  users: (params) => adminHttp.get('/admin/users', { params }),
  // 可按 q、unit_type、building、unit_no、floor、room、owner_name、owner_phone 组合查询。
  // quality=all/no_owner/missing_phone/unset_type 返回当前查询范围内的 quality_counts。
  registryUnits: (params) => adminHttp.get('/admin/registry/units', { params }),
  registryFilterOptions: () => adminHttp.get('/admin/registry/units/filter-options'),
  // 新增和编辑可携带 owners 原子保存，省略则保留原业主，传 [] 则清空。
  createRegistryUnit: (data) => adminHttp.post('/admin/registry/units', data),
  updateRegistryUnit: (id, data) => adminHttp.patch(`/admin/registry/units/${id}`, data),
  deleteRegistryUnit: (id) => adminHttp.delete(`/admin/registry/units/${id}`),
  // owners: [{ id?, name, phones: [手机号] }]，全量替换（IFC-156）
  registryOwners: (id, owners) => adminHttp.put(`/admin/registry/units/${id}/owners`, { owners }),
  importRegistry: (file, dryRun) => {
    const body = new FormData()
    body.append('file', file)
    return adminHttp.post('/admin/registry/import', body, {
      params: dryRun ? { dry_run: 1 } : undefined,
      timeout: IMPORT_REQUEST_TIMEOUT_MS
    })
  },
  importTemplate: (fileType) =>
    adminHttp.get('/admin/registry/import/template', { params: { file_type: fileType }, responseType: 'blob' }),
  importSpec: () => adminHttp.get('/admin/registry/import/spec'),
  appeals: (params) => adminHttp.get('/admin/appeals', { params }),
  decideAppeal: (id, decision, rejectReason, note) =>
    adminHttp.post(`/admin/appeals/${id}/decision`,
      { decision, reject_reason: rejectReason, ...(note ? { note } : {}) }),
  memberships: (params) => adminHttp.get('/admin/memberships', { params }),
  membershipImpact: (membershipId) => adminHttp.get('/admin/memberships/revoke', { params: { membership_id: membershipId } }),
  revokeMembership: (userId, unitId, expected) => adminHttp.post('/admin/memberships/revoke', {
    user_id: userId, unit_id: unitId, ...(expected ? { expected } : {})
  }),
  seats: (params) => adminHttp.get('/admin/committee/seats', { params }),
  createSeat: (data) => adminHttp.post('/admin/committee/seats', data),
  previewSeat: (data) => adminHttp.post('/admin/committee/seats/preview', data),
  updateSeat: (id, data) => adminHttp.patch(`/admin/committee/seats/${id}`, data),
  deleteSeat: (id, expected) => expected
    ? adminHttp.delete(`/admin/committee/seats/${id}`, { data: { expected } })
    : adminHttp.delete(`/admin/committee/seats/${id}`),
  committeeConfig: () => adminHttp.get('/admin/committee/config'),
  // 席位授予给清册业主（MOD-152 / IFC-350/351）：逐级选房、业主候选与姓名/手机号搜索（管理员可见完整手机号）
  unitOptions: (params) => adminHttp.get('/admin/registry/unit-options', { params }),
  ownerCandidates: (params) => adminHttp.get('/admin/committee/owner-candidates', { params }),
  ownerSearch: (params) => adminHttp.get('/admin/committee/owner-search', { params }),
  updateCommitteeConfig: (data) => adminHttp.put('/admin/committee/config', data),
  flows: (params) => adminHttp.get('/admin/approval/flows', { params }),
  createFlow: (data) => adminHttp.post('/admin/approval/flows', data),
  updateFlow: (id, data) => adminHttp.put(`/admin/approval/flows/${id}`, data),
  deleteFlow: (id, version) => version
    ? adminHttp.delete(`/admin/approval/flows/${id}`, { data: { expected_version: version } })
    : adminHttp.delete(`/admin/approval/flows/${id}`),
  auditLogs: (params) => adminHttp.get('/admin/audit-logs', { params }),
  systemConfigAll: () => adminHttp.get('/admin/system-config'),
  systemConfig: (key) => adminHttp.get(`/admin/system-config/${key}`),
  updateSystemConfig: (key, value) => adminHttp.put(`/admin/system-config/${key}`, { value }),
  downloadAttachment: (id) => adminHttp.get(`/attachments/${id}/download`, { responseType: 'blob' }),
  // 管理员令牌可读的财务数据：报销/备用金列表（/admin/claims）。收入表录入/生成报表属业委会成员权限，不在管理端
  claims: (params) => adminHttp.get('/admin/claims', { params }),

  // ---- 内容中心（IFC-190~231）----
  contentPosts: (params) => adminHttp.get('/admin/content/posts', { params }),
  contentCategories: () => adminHttp.get('/admin/content/categories'),
  saveContentCategories: (categories) => adminHttp.put('/admin/content/categories', { categories }),
  createContentPost: (data) => adminHttp.post('/admin/content/posts', data),
  contentPost: (id) => adminHttp.get(`/admin/content/posts/${id}`),
  updateContentPost: (id, data) => adminHttp.patch(`/admin/content/posts/${id}`, data),
  publishContentPost: (id, updatedAt) => adminHttp.post(`/admin/content/posts/${id}/publish`, { updated_at: updatedAt }),
  offlineContentPost: (id) => adminHttp.post(`/admin/content/posts/${id}/offline`, {}),
  deleteContentPost: (id) => adminHttp.delete(`/admin/content/posts/${id}`),
  confirmContentText: (id, updatedAt) => adminHttp.post(`/admin/content/posts/${id}/confirm-text`, { updated_at: updatedAt }),
  previewContent: (data) => adminHttp.post('/admin/content/preview', data),
  styleTemplates: () => adminHttp.get('/admin/content/style-templates'),
  createStyleTemplate: (data) => adminHttp.post('/admin/content/style-templates', data),
  updateStyleTemplate: (id, data) => adminHttp.put(`/admin/content/style-templates/${id}`, data),
  deleteStyleTemplate: (id) => adminHttp.delete(`/admin/content/style-templates/${id}`),
  mediaList: (params) => adminHttp.get('/admin/content/media', { params }),
  uploadMedia: async (file, title, { preserveOriginal = false } = {}) => {
    const prepared = await compressImage(file, { preserveOriginal })
    const body = new FormData()
    body.append('file', prepared)
    if (title) body.append('title', title)
    // 外网经反向代理传输文件，使用独立上传时限。
    return adminHttp.post('/admin/content/media', body, {
      timeout: 180000,
      timeoutErrorMessage: '素材上传超时（已等待3分钟），请检查网络后重试'
    })
  },
  renameMedia: (id, title) => adminHttp.patch(`/admin/content/media/${id}`, { title }),
  deleteMedia: (id) => adminHttp.delete(`/admin/content/media/${id}`),
  saveMedia: (id) => adminHttp.post(`/admin/content/media/${id}/save`, {}),
  contentServices: () => adminHttp.get('/admin/content/services'),
  saveContentService: (type, data) => adminHttp.put(`/admin/content/services/${type}`, data),
  testContentService: (type) => adminHttp.post(`/admin/content/services/${type}/test`, {}),
  llmOptions: () => adminHttp.get('/admin/content/llm/options'),
  promptTemplates: () => adminHttp.get('/admin/content/prompt-templates'),
  createPromptTemplate: (data) => adminHttp.post('/admin/content/prompt-templates', data),
  updatePromptTemplate: (id, data) => adminHttp.put(`/admin/content/prompt-templates/${id}`, data),
  deletePromptTemplate: (id) => adminHttp.delete(`/admin/content/prompt-templates/${id}`),
  aiText: (data) => adminHttp.post('/admin/content/ai/text', data),
  aiImage: (data) => adminHttp.post('/admin/content/ai/image', data),
  aiVideo: (data) => adminHttp.post('/admin/content/ai/video', data),
  contentJob: (id) => adminHttp.get(`/admin/content/jobs/${id}`),
  contentJobs: (params) => adminHttp.get('/admin/content/jobs', { params }),
  wechatSync: () => adminHttp.get('/admin/content/wechat-sync'),
  changeWechatSync: (data) => adminHttp.put('/admin/content/wechat-sync', data),
  platformAccounts: () => adminHttp.get('/admin/content/platform-accounts'),
  createPlatformAccount: (data) => adminHttp.post('/admin/content/platform-accounts', data),
  updatePlatformAccount: (id, data) => adminHttp.patch(`/admin/content/platform-accounts/${id}`, data),
  deletePlatformAccount: (id) => adminHttp.delete(`/admin/content/platform-accounts/${id}`),
  pushDrafts: (postId, accountIds, publishedAt) =>
    adminHttp.post(`/admin/content/posts/${postId}/drafts`, { account_ids: accountIds, published_at: publishedAt }),
  retryDraft: (pushId) => adminHttp.post(`/admin/content/drafts/${pushId}/retry`, {}),
  draftHistory: (postId, params) => adminHttp.get(`/admin/content/posts/${postId}/drafts/history`, { params }),
  exportPack: (postId, platform, publishedAt) =>
    adminHttp.get(`/admin/content/posts/${postId}/export-pack`, { params: { platform, published_at: publishedAt }, responseType: 'blob' }),
  copyPack: (postId, platform, publishedAt) =>
    adminHttp.get(`/admin/content/posts/${postId}/copy`, { params: { platform, published_at: publishedAt } }),
  contentSettings: () => adminHttp.get('/admin/content/settings'),
  updateContentSettings: (values) => adminHttp.put('/admin/content/settings', { values })
}

export const infoApi = {
  // publication 含 cover_url 原图、cover_thumbnail_url 独立小图；小图已应用 cover_crop，不再次裁剪。
  list: (params) => http.get('/info/posts', { params }),
  // 详情和阅读统计返回 interaction_enabled，关闭时省略全部互动及阅读计数。
  detail: (id, fmt = 'html', params) => http.get(`/info/posts/${id}`, { params: { fmt, ...params } }),
  engagement: (id) => http.get(`/info/posts/${id}/engagement`),
  read: (id) => http.post(`/info/posts/${id}/read`),
  like: (id, liked) => http.put(`/info/posts/${id}/like`, { liked }),
  comments: (id, params) => http.get(`/info/posts/${id}/comments`, { params }),
  comment: (id, body, parentId = null) => http.post(`/info/posts/${id}/comments`, { body, parent_id: parentId }),
  likeComment: (id, commentId, liked) => http.put(`/info/posts/${id}/comments/${commentId}/like`, { liked })
}

export { admin }

// Cyber SourceRef: optional article, chunk_ids and excerpt_hash are passed through unchanged.

// Cyber SourceRef v2 publication evidence: evidence_version=2, images[{media_id,sha256,text_hash}].

// Cyber orchestration.react: bounded state, gaps, stop_reason, observed_tasks and append-only plan revisions pass through unchanged.
