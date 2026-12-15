const fs = require('node:fs')
const path = require('node:path')
const postcss = require('postcss')
const parseSelector = require('postcss-selector-parser')

// 只检查微信组件产物，页面与 app.wxss 中的全局样式不受组件选择器规则限制。
function checkComponentStyles(dir) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const file = path.join(dir, entry.name)
    if (entry.isDirectory()) {
      checkComponentStyles(file)
      continue
    }
    if (!entry.name.endsWith('.wxss')) continue
    const config = file.replace(/\.wxss$/, '.json')
    if (!fs.existsSync(config) || !JSON.parse(fs.readFileSync(config, 'utf8')).component) continue
    postcss.parse(fs.readFileSync(file, 'utf8'), { from: file }).walkRules(rule => {
      if (rule.parent.type === 'atrule' && rule.parent.name.endsWith('keyframes')) return
      parseSelector().astSync(rule.selector).walk(node => {
        if (['tag', 'id', 'attribute'].includes(node.type)) {
          throw rule.error('微信组件不支持此选择器 ' + rule.selector)
        }
      })
    })
  }
}

module.exports = { checkComponentStyles }
