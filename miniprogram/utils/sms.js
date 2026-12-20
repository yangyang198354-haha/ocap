import { SMS_CODE_SENT } from '../../shared/sms.mjs'

export function showSmsCodeSent() {
  uni.showToast({ title: SMS_CODE_SENT, icon: 'none', duration: 3500 })
}

// 数字键盘只限定输入方式。验证码可能以 0 开头，提交时始终保留字符串。
export function numericInput(event) {
  return String(event.detail?.value ?? event.target?.value ?? '')
}
