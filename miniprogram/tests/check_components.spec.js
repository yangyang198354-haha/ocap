import { expect, it } from 'vitest'
import fs from 'node:fs'
import path from 'node:path'
import os from 'node:os'
import { checkComponentScripts } from '../scripts/check-components.cjs'

it('微信构建发现被同名工具脚本占用的组件入口', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'ocap-component-'))
  const files = { 'Form.wxml':'<view/>', 'Form.json':'{"component":true}', 'Form.js':'exports.label = "test"', 'Form2.js':'wx.createComponent({})' }
  try {
    for (const [name, body] of Object.entries(files)) fs.writeFileSync(path.join(dir,name),body)
    expect(() => checkComponentScripts(dir)).toThrow('微信组件缺少注册入口')
    fs.writeFileSync(path.join(dir,'Form.js'),files['Form2.js'])
    expect(() => checkComponentScripts(dir)).not.toThrow()
  } finally {
    for (const name of Object.keys(files)) fs.unlinkSync(path.join(dir,name))
    fs.rmdirSync(dir)
  }
})
