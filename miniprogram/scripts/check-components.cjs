const fs = require('node:fs')
const path = require('node:path')

// 在发布暂存目录前检查 uni-app 编译结果。大小写冲突时，组件可能被改名为 Foo2.js，
// 实际被引用的 Foo.js 却只含普通工具函数，微信会找不到组件注册入口。
function checkComponentScripts(dir) {
  const files = fs.readdirSync(dir, { withFileTypes: true })
  const names = new Set(files.map(entry => entry.name))
  for (const entry of files) {
    if (entry.isDirectory()) {
      checkComponentScripts(path.join(dir, entry.name))
      continue
    }
    if (!entry.name.endsWith('.wxml')) continue
    // 微信编译器会静默覆盖同一标签上的重复绑定，Vue 单测无法捕获。
    const template = fs.readFileSync(path.join(dir, entry.name), 'utf8')
    for (const [tag] of template.matchAll(/<[\w-]+(?:[^>"']|"[^"]*"|'[^']*')*>/g)) {
      const bindings = new Set()
      for (const [, name] of tag.matchAll(/\s((?:capture-)?(?:bind|catch):?[\w-]+)\s*=/g)) {
        const key = name.replace(':', '')
        if (bindings.has(key)) throw new Error('微信事件重复绑定 ' + name + ' ' + path.join(dir, entry.name))
        bindings.add(key)
      }
    }
    const base = path.basename(entry.name, '.wxml')
    if (!names.has(base + '.json')) continue
    const config = JSON.parse(fs.readFileSync(path.join(dir, base + '.json'), 'utf8'))
    if (!config.component) continue
    const script = base + '.js'
    const target = path.join(dir, script)
    if (!names.has(script) || !/(?:\bcreateComponent|^\s*Component)\s*\(/m.test(fs.readFileSync(target, 'utf8'))) {
      throw new Error('微信组件缺少注册入口，请检查同名脚本和大小写冲突 ' + target)
    }
  }
}

module.exports = { checkComponentScripts }
