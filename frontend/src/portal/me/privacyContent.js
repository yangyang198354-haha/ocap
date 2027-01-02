import { privacySections } from '../../../../shared/privacy.mjs'
export { PRIVACY_TITLE, PRIVACY_BOOK, PRIVACY_REQUIRED, PRIVACY_VERSION } from '../../../../shared/privacy.mjs'

export const PRIVACY_SECTIONS = privacySections({
  device: '选择头像或上传附件时，您可以通过浏览器选择文件。使用语音输入需要麦克风权限。使用赛博宇宙时，您提交的内容和相关资料会用于该功能，请勿输入无关的个人信息。',
  session: '网站通过浏览器保存登录状态和界面设置。'
})
