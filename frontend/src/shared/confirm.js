// MOD-082 / IFC-279：不可逆操作的二次确认（取消/关闭 → false，页面不得发请求）
import { h } from 'vue'
import { ElMessageBox } from 'element-plus'

export const CONFIRM_TEXTS = {
  revokeMembership: { title: '撤销平台业主身份', consequences: ['该用户将失去该房屋对应的平台权限', '撤销户主身份将触发平台户主接任，相关平台角色权限可能随之失效'] },
  revokeSeat: { title: '撤销平台角色', consequences: ['该角色在平台内的权限将失效，不影响实际任职'] },
  deleteUnit: { title: '删除专有部分', consequences: ['该专有部分及其业主、手机号登记将被删除', '已认证该房屋的用户将失去相应身份'] },
  deleteFlow: { title: '删除审批流程', consequences: ['流程配置将被永久删除', '已被审批记录使用的流程不能删除，只能停用'] },
  voidIncome: { title: '作废收入表', consequences: ['已生效的收入将从台账中作废', '季报、年报和后续结余将自动更新', '此操作不可撤销'] },
  withdrawResolution: { title: '撤回决议', consequences: ['决议将退出审批，需修改后重新提交'] },
  withdrawClaim: { title: '撤回申请', consequences: ['申请将退出审批，需修改后重新提交'] },
  withdrawIncome: { title: '撤回收入表', consequences: ['收入表将退出审批，需修改后重新提交'] },
  deleteIncome: { title: '删除收入表', consequences: ['仅草稿或已撤回的收入表可删除', '删除后不再出现在列表中，如需恢复请联系管理员'] },
  withdrawHistoricalExpense: { title: '撤回历史支出导入', consequences: ['该批次将退出审批，不会写入台账', '可修改后重新导入'] },
  removeResident: { title: '移除同住人', consequences: ['该用户在本房屋将不再是同住人', '其在其他房屋的身份不变'] },
  leaveUnit: { title: '退出同住人身份', consequences: ['你在本房屋将不再是同住人', '若无其他身份将回到游客'] },
  cancelAccount: {
    title: '注销账号',
    consequences: ['平台户主身份将按接任规则处理', '该账号的业委会或业主代表角色权限将失效', '待处理的同住申请和房屋关联申请将关闭', '账号不可恢复']
  }
}

export async function confirmDanger(key, vars = {}) {
  const spec = CONFIRM_TEXTS[key]
  if (!spec) throw new Error(`未知的确认类型：${key}`)
  const lines = [...(vars.name ? [`对象：${vars.name}`] : []), ...spec.consequences, ...(vars.effects || [])]
  try {
    await ElMessageBox.confirm(h('div', lines.map((line) => h('p', line))), spec.title, {
      type: 'warning',
      confirmButtonText: `确认${spec.title}`,
      confirmButtonClass: 'button-confirm-danger',
      cancelButtonText: '取消'
    })
    return true
  } catch (e) {
    return false
  }
}
