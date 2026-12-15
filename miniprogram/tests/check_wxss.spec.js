import { afterEach, describe, expect, it } from 'vitest'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { checkComponentStyles } from '../scripts/check-wxss.cjs'

let dir
function fixture(styles, component = true) {
  dir = fs.mkdtempSync(path.join(os.tmpdir(), 'ocap-wxss-'))
  fs.writeFileSync(path.join(dir, 'test.json'), JSON.stringify({ component }))
  fs.writeFileSync(path.join(dir, 'test.wxss'), styles)
}
afterEach(() => {
  fs.unlinkSync(path.join(dir, 'test.json'))
  fs.unlinkSync(path.join(dir, 'test.wxss'))
  fs.rmdirSync(dir)
})

describe('微信组件构建前的样式检查', () => {
  it.each(['.bar button.x', '.card, image', 'checkbox-group', '.card #row', '.action[disabled]'])('识别受限选择器 %s', selector => {
    fixture('@media (max-width: 450px) { ' + selector + ' { margin: 0 } }')
    expect(() => checkComponentStyles(dir)).toThrow('微信组件不支持此选择器')
  })
  it('允许类名、伪元素、颜色和关键帧', () => {
    fixture('.card .btn::after { color: #fff } @keyframes move { from {top: 0} to {top: 1px} }')
    expect(() => checkComponentStyles(dir)).not.toThrow()
  })
  it('保留页面和全局样式', () => {
    fixture('button[disabled] { opacity: .5 }', false)
    expect(() => checkComponentStyles(dir)).not.toThrow()
  })
})
