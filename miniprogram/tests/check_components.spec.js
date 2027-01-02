import { expect, it } from 'vitest'
import fs from 'node:fs'
import path from 'node:path'
import os from 'node:os'
import { checkComponentScripts } from '../scripts/check-components.cjs'
import { fileURLToPath } from 'node:url'

it('微信自定义底栏包含原生组件入口和模板', () => {
  const dir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../custom-tab-bar')
  expect(JSON.parse(fs.readFileSync(path.join(dir, 'index.json'), 'utf8')).component).toBe(true)
  expect(fs.existsSync(path.join(dir, 'index.wxml'))).toBe(true)
  expect(() => checkComponentScripts(dir)).not.toThrow()
})

it('构建阻止同一标签上的重复微信事件，不影响不同标签', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'ocap-binding-'))
  const file = path.join(dir, 'Form.wxml')
  try {
    fs.writeFileSync(file, '<signature-pad bindupdateModelValue="{{o}}" u-p="{{q}}" bindupdateModelValue="{{p}}"/>')
    expect(() => checkComponentScripts(dir)).toThrow('微信事件重复绑定')
    fs.writeFileSync(file, '<text bindtap="{{a}}" bind:tap="{{b}}"/>')
    expect(() => checkComponentScripts(dir)).toThrow('微信事件重复绑定')
    fs.writeFileSync(file, '<text bindtap="{{a}}"/><text bindtap="{{b}}"/>')
    expect(() => checkComponentScripts(dir)).not.toThrow()
  } finally {
    fs.unlinkSync(file)
    fs.rmdirSync(dir)
  }
})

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
