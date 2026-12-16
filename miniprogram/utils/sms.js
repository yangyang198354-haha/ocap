import { SMS_CODE_SENT } from '../../shared/sms.mjs'

export function showSmsCodeSent() {
  uni.showToast({ title: SMS_CODE_SENT, icon: 'none', duration: 3500 })
}
