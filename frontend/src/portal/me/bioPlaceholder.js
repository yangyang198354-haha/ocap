// 个性签名空态文案随主题变化；放在 .js 主题适配模块中，业务 .vue 不出现风格字面量（ADR-080-02）
export const BIO_PLACEHOLDER = {
  neon: '写一句个性签名吧',
  bento: '写一句个性签名吧',
  terminal: '添加个性签名'
}
export const BIO_PLACEHOLDER_DEFAULT = '写一句个性签名吧'

export function bioPlaceholderFor(themeKey) {
  return BIO_PLACEHOLDER[themeKey] || BIO_PLACEHOLDER_DEFAULT
}
