import { PRIVACY_BOOK, privacySections } from '../../shared/privacy.mjs'
export { PRIVACY_BOOK, PRIVACY_VERSION } from '../../shared/privacy.mjs'

export const PRIVACY_URL = '/pages/privacy/index'
export const PRIVACY_SECTIONS = privacySections({
  device: '选择头像、拍照或上传附件时，小程序会使用微信提供的相机、选图或文件选择功能。保存邀请海报需要相册写入权限。点击复制时，小程序会将红枫号、邀请链接、文章链接或天气来源链接写入剪贴板，不读取原有内容。',
  session: '小程序在本机保存登录令牌和界面设置。系统记录您同意' + PRIVACY_BOOK + '的版本与时间。版本更新后，后续登录须确认当前版本。'
})
