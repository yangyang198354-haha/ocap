import { http, setToken, getToken, upload, uploadForm, apiUrl } from '@/utils/http'
import { PRIVACY_VERSION } from '@/utils/privacy'

const loginOptions = (rememberMe, privacyAgreed) => ({
  client: 'miniapp', remember_me: rememberMe === true,
  privacy_agreed: privacyAgreed === true, privacy_version: PRIVACY_VERSION
})

// 赛博宇宙语音转写：音频经 uni.uploadFile 直传，保留 notice_version 同意版本
export const cyberTranscribe = (filePath, noticeVersion) => new Promise((resolve, reject) => uni.uploadFile({
    url: apiUrl('/cyber/transcriptions'), filePath, name: 'audio', formData: { notice_version: noticeVersion },
    header: { Authorization: `Bearer ${getToken()}` },
    success: response => { try { const body = JSON.parse(response.data); if (response.statusCode !== 200) throw new Error(body.message || '识别失败'); resolve(body) } catch (error) { reject(error) } },
    fail: () => reject(new Error('语音上传失败'))
  }))

export const api = {
  cyberNewMeditation: () => http.post('/cyber/meditations', {}),
  cyberMeditations: (page, q = '') => http.get('/cyber/meditations', { page, page_size: 30, q }),
  cyberRenameMeditation: (id, title) => http.put(`/cyber/meditations/${id}`, { title }),
  cyberRemoveMeditation: id => http.delete(`/cyber/meditations/${id}`),
  cyberMeditation: (id, params) => http.get(`/cyber/meditations/${id}`, params),
  cyberCapabilities: () => http.get('/cyber/capabilities'),
  cyberConnect: data => http.post('/cyber/inquiries', data),
  cyberDisconnect: id => http.post(`/cyber/inquiries/${id}/disconnect`, {}),
  sendCode: (target, purpose, targetType = 'PHONE') =>
    http.post('/auth/codes', { target, purpose, target_type: targetType }),
  // 勾选记住我为 15 天；三种登录方式均提交隐私同意。
  loginByCode: (phone, code, rememberMe = false, privacyAgreed = false) =>
    http.post('/auth/login/code', { phone, code, ...loginOptions(rememberMe, privacyAgreed) }),
  // 密码登录：identifier 为账号或手机号（REQ-FUNC-003 / AC-003-02）
  loginByPassword: (identifier, password, rememberMe = false, privacyAgreed = false) =>
    http.post('/auth/login/password', { identifier, password, ...loginOptions(rememberMe, privacyAgreed) }),
  loginByWechat: (code, rememberMe = false, privacyAgreed = false) =>
    http.post('/auth/wechat/miniapp', { code, ...loginOptions(rememberMe, privacyAgreed) }),
  register: (phone, code, email, rememberMe, privacyAgreed) => http.post('/auth/register', { phone, code, email, ...loginOptions(rememberMe, privacyAgreed) }),
  resetPassword: (email, code, password, passwordConfirm) =>
    http.post('/auth/password/reset', { email, code, password, confirm_password: passwordConfirm }),
  logout: () => http.post('/auth/logout', {}),
  me: (params) => http.get('/me', params),
  // 我的房屋聚合（IFC-261）与当前规则限制（IFC-272）
  housing: () => http.get('/me/housing'),
  // 手机号匹配清册后的引导确认（IFC-332/333/334）：请求不带手机号与姓名，服务端按本人已验证手机号重算
  registryMatches: () => http.get('/me/registry-matches'),
  confirmRegistryMatches: (unitIds) => http.post('/me/registry-matches/confirm', { unit_ids: unitIds }),
  dismissRegistryMatches: () => http.post('/me/registry-matches/dismiss', {}),
  limits: () => http.get('/system/limits'),
  profile: () => http.get('/me/profile'),
  updateProfile: (data) => http.patch('/me/profile', data),
  setPassword: (data) => http.put('/me/password', data),
  userProfile: (id) => http.get(`/users/${id}/profile`),
  // 界面风格偏好（IFC-142/143）
  theme: () => http.get('/me/theme'),
  setTheme: (theme) => http.put('/me/theme', { theme }),
  // 绑定/换绑手机号；遇到已属他人的手机号后端会合并账号，返回 { merged, token?, user? }
  sendMeCode: (purpose, target) => http.post('/me/codes', target ? { purpose, target } : { purpose }),
  // MOD-182 / IFC-401：邮箱验证与账号注销（复用后端既有接口）
  verifyEmail: (email, code) => http.post('/me/email/verify', { email, code }),
  cancelAccount: (phone, code) => http.post('/me/cancel', { phone, code }),
  bindPhoneGuided: (phone, code, confirm_merge) => http.post('/me/phone/bind-guided', { phone, code, confirm_merge }),
  bindPhone: (phone, code) => http.post('/me/phone/bind', { phone, code }),
  bindPhoneGuided: (phone, code, confirm_merge) => http.post('/me/phone/bind-guided', { phone, code, confirm_merge }),
  changePhone: (oldPhone, newPhone, oldCode, newCode) =>
    http.post('/me/phone/change', { old_phone: oldPhone, new_phone: newPhone, old_code: oldCode, new_code: newCode }),
  // 返回 { level, skipped, has_empty, options }；level=room 时每项含 label/unit_type_label/area（IFC-152）
  options: (params) => http.get('/units/options', params),
  certify: (unitId, name) => http.post('/certifications', { unit_id: unitId, name }),
  // data: { unit_id, owner_name, proof_ids: [附件 id 1~5 个] }，后端要求产权人名字与至少一份产权证明
  createAppeal: (data) => http.post('/appeals', data),
  myAppeals: () => http.get('/appeals/mine'),
  withdrawAppeal: (id) => http.post(`/appeals/${id}/withdraw`, {}),
  // 同住人链路（REQ-FUNC-142~145）
  invite: (kind, unit_id) => http.post('/invitations', { kind, unit_id }),
  resolveInvite: (token) => http.post('/invitations/resolve', { token }),
  revokeInvite: (token) => http.post('/invitations/revoke', { token }),
  createResidentApplication: (data) => http.post('/resident-applications', data),
  myResidentApplications: () => http.get('/resident-applications/mine'),
  residentApplicationsToReview: () => http.get('/resident-applications/to-review'),
  approvedResidentApplications: () => http.get('/resident-applications/approved'),
  withdrawResidentApplication: (id) => http.post(`/resident-applications/${id}/withdraw`, {}),
  decideResidentApplication: (id, decision, options = {}) => http.post(`/resident-applications/${id}/decision`, { decision, ...options }),
  removeResident: (unitId, userId) => http.delete(`/units/${unitId}/residents/${userId}`),
  leaveUnit: (unitId) => http.post(`/units/${unitId}/leave`, {}),
  upload,
  resolutions: (scope = 'public', params) => http.get('/resolutions', { scope, ...params }),
  resolution: (id, params) => http.get(`/resolutions/${id}`, params),
  createResolution: (data) => http.post('/resolutions', data),
  resolutionParticipants: (id, params) => http.get(`/resolutions/${id}/participants`, params),
  withdrawResolution: (id) => http.post(`/resolutions/${id}/withdraw`, {}),
  resubmitResolution: (id, data) => http.post(`/resolutions/${id}/resubmit`, data),
  vote: (id, choice, revision) => http.post(`/resolutions/${id}/votes`, { choice, ...(revision ? { revision } : {}) }),
  polls: (params) => http.get('/polls', params),
  createPoll: (data) => http.post('/polls', data),
  poll: (id, params) => http.get(`/polls/${id}`, params),
  pollParticipants: (id, params) => http.get(`/polls/${id}/participants`, params),
  // answers: [{ question_id, value }]；多选题 value 为选项数组
  respond: (id, answers, unitId) => http.post(`/polls/${id}/responses`, { answers, ...(unitId ? { unit_id: unitId } : {}) }),
  pollResult: (id) => http.get(`/polls/${id}/result`),
  // 报销 / 备用金 / 核销（与 Web 相同的后端接口）
  claims: (params) => http.get('/claims', params),
  // 启用账户（默认账户与余额；小程序报销/备用金选择入账账户）
  categories: () => http.get('/ledger/categories'),
  accounts: (params) => http.get('/ledger/accounts/summary', params),
  flows: (scope) => http.get('/approval/flows', { scope }),
  createReimbursement: (data) => http.post('/claims/reimbursements', data),
  createAdvance: (data) => http.post('/claims/advances', data),
  createSettlement: (data) => http.post('/claims/settlements', data),
  withdrawClaim: (id) => http.post(`/claims/${id}/withdraw`, {}),
  tasks: (params) => http.get('/approval/tasks', params),
  decide: (instanceId, action, comment, signature = {}) => http.post(`/approval/instances/${instanceId}/decision`, { action, comment, ...signature }),
  claim: (id) => http.get(`/claims/${id}`),
  signatureTemplate: () => http.get('/approval/signature-template'),
  saveSignatureTemplate: (drawing, expectedVersion) => http.put('/approval/signature-template', { drawing, expected_version: expectedVersion }),
  deleteSignatureTemplate: (expectedVersion) => http.delete('/approval/signature-template', { expected_version: expectedVersion }),
  instance: (instanceId, params) => http.get(`/approval/instances/${instanceId}`, params),
  entries: (params) => http.get('/ledger/entries', params),
  reports: (params) => http.get('/ledger/reports', params),
  report: (id, accountId) => http.get(`/ledger/reports/${id}`, accountId ? { account_id: accountId } : undefined),
  generateReport: (data) => http.post('/ledger/reports/generate', data),
  incomeSheets: (params) => http.get('/admin/income/sheets', params),
  incomeSheet: (id) => http.get(`/admin/income/sheets/${id}`),
  createIncomeSheet: (data) => http.post('/admin/income/sheets', data),
  updateIncomeSheet: (id, data) => http.put(`/admin/income/sheets/${id}`, data),
  previewIncome: (file, accountId, fileName, mapping) => uploadForm('/admin/income/sheets/preview', file, { account_id: accountId, ...(fileName ? { file_name: fileName } : {}), ...(mapping ? { category_map: JSON.stringify(mapping) } : {}) }),
  previewHistory: (file, accountId, fileName, mapping) => uploadForm('/admin/ledger/historical-expenses/preview', file, { account_id: accountId, ...(fileName ? { file_name: fileName } : {}), ...(mapping ? { category_map: JSON.stringify(mapping) } : {}) }),
  importIncomeSheet: (file, accountId, previewId, fileName, mapping) => uploadForm('/admin/income/sheets/import', file,
    { account_id: accountId, ...(fileName ? { file_name: fileName } : {}), ...(mapping ? { category_map: JSON.stringify(mapping) } : {}), ...(previewId ? { preview_id: previewId } : {}) }),
  changeIncomeSheet: (id, action, data = {}) => ({
    submit: () => http.post(`/admin/income/sheets/${id}/submit`, data),
    resubmit: () => http.post(`/admin/income/sheets/${id}/resubmit`, data),
    withdraw: () => http.post(`/admin/income/sheets/${id}/withdraw`, data),
    void: () => http.post(`/admin/income/sheets/${id}/void`, data),
    delete: () => http.post(`/admin/income/sheets/${id}/delete`, data)
  }[action]()),
  historicalExpenses: (params) => http.get('/admin/ledger/historical-expenses/batches', params),
  historicalExpense: (id) => http.get(`/admin/ledger/historical-expenses/batches/${id}`),
  importHistoricalExpenses: (file, accountId, flowId, previewId, fileName, mapping) =>
    uploadForm('/admin/ledger/historical-expenses/import', file, { account_id: accountId, ...(fileName ? { file_name: fileName } : {}), ...(mapping ? { category_map: JSON.stringify(mapping) } : {}), approval_flow_id: flowId, ...(previewId ? { preview_id: previewId } : {}) }),
  changeHistoricalExpense: (id, action, data = {}) => ({
    withdraw: () => http.post(`/admin/ledger/historical-expenses/batches/${id}/withdraw`, data),
    void: () => http.post(`/admin/ledger/historical-expenses/batches/${id}/void`, data)
  }[action]()),
  // publication 附带 cover_url 原图及 cover_thumbnail_url 小图（已应用 cover_crop），正文契约不变。
  // 发现列表、详情和阅读统计返回 interaction_enabled，关闭时省略全部互动及阅读计数。
  infoPosts: (params) => http.get('/info/posts', params),
  infoPost: (id, params) => http.get(`/info/posts/${id}`, { fmt: 'blocks', ...params }),
  infoEngagement: (id) => http.get(`/info/posts/${id}/engagement`),
  infoRead: (id) => http.post(`/info/posts/${id}/read`),
  infoLike: (id, liked) => http.put(`/info/posts/${id}/like`, { liked }),
  infoComments: (id, params) => http.get(`/info/posts/${id}/comments`, params),
  infoComment: (id, body, parentId = null) => http.post(`/info/posts/${id}/comments`, { body, parent_id: parentId }),
  infoLikeComment: (id, commentId, liked) => http.put(`/info/posts/${id}/comments/${commentId}/like`, { liked })
}

export { setToken, getToken }
