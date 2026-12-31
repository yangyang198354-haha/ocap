// 手动预览导出开关：OCAP_VISUAL_EXPORT=1；实际页面由测试中的 uni 替身提供示例数据。
import fs from 'node:fs'
import { registeredPages } from './registeredPages'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..')
const out = path.join(root, 'output/miniprogram_theme_refresh/previews')
const read = rel => fs.readFileSync(path.join(root, rel), 'utf8')
const styles = source => [...source.matchAll(/<style[^>]*>([\s\S]*?)<\/style>/g)].map(m => m[1]).join('\n')
const pages = registeredPages(JSON.parse(read('miniprogram/pages.json')))
const scale = text => text.replace(/([\d.]+)rpx/g, (_, n) => `${Number(n) / 7.5}vw`)

export function exportVisual(page, key, html, variant = '') {
  if (process.env.OCAP_VISUAL_EXPORT !== '1') return
  fs.mkdirSync(out, { recursive: true })
  const shared = ['App.vue', 'components/ThemeRoot.vue', 'components/HomeWeather.vue', 'components/BalanceTrend.vue', 'components/PortalTabs.vue', 'components/RichBlocks.vue']
    .map(rel => styles(read(`miniprogram/${rel}`))).join('\n')
  let css = read('miniprogram/theme/generated/themes.scss') + read('shared/home-weather.css') + shared + read('miniprogram/theme/components.css') + read('miniprogram/theme/dashboard.css') + read('miniprogram/theme/workbench.css') + styles(read(`miniprogram/${page}.vue`))
  // 预览器将小程序标签换成 HTML，工作台的数字与标签选择器也要对应。
  css = css.replaceAll('.wb-stats view', '.wb-stats div').replace(/(\.wb-stats[^{}]*?) text\b/g, '$1 span')
  if (page.startsWith('pages/resolutions/') || page === 'pages/polls/detail') {
    css += read('miniprogram/theme/resolutions.css').replace(/\.res-(counts|tally)[^{]*/g, selector =>
      selector.replace(/\bview\b/g, 'div').replace(/\btext\b/g, 'span'))
    css += 'input{border:0;background:transparent;color:inherit}'
  }
  if (page === 'pages/info/detail') css += styles(read('miniprogram/components/InfoDiscussion.vue'))
  if (page === 'pages/info/index') css += 'scroll-view{display:block;overflow:auto;scrollbar-width:none}input{border:0;background:transparent;color:inherit}'
  if (page === 'pages/me/index') {
    for (const rel of ['pages/account/panes/ProfilePane.vue', 'components/LogoutButton.vue', 'components/AvatarChooser.vue']) {
      css += styles(read('miniprogram/' + rel))
    }
  }
  if (page === 'pages/login/index') css += read('miniprogram/pages/login/login-aligned.css')
  if (page === 'pages/index/index') css += read('miniprogram/theme/welcome-layout.css')
  if (['pages/login/index', 'pages/index/index'].includes(page)) css += read('miniprogram/theme/welcome-maple.css')
  if (page === 'pages/polls/detail') css += styles(read('miniprogram/pages/polls/Questions.vue'))
  if (page.startsWith('pages/reports/')) css += styles(read('miniprogram/pages/reports/LedgerRows.vue'))
  css += read('miniprogram/theme/mobile.css')
  css = scale(css.replace(/@import[^;]+;/g, '')).replaceAll("/static/", '../../../miniprogram/static/')
  html = scale(html).replace(/<view\b/g, '<div').replaceAll('</view>', '</div>')
    .replaceAll('/api/v1/static/login/', '/static/login/')
    .replace(/<text\b/g, '<span').replaceAll('</text>', '</span>')
    .replace(/<image\b/g, '<img').replaceAll('</image>', '')
    .replaceAll(' checked="false"', '')
    .replace(/<checkbox(?=[\s>])/g, '<input type="checkbox"').replaceAll('</checkbox>', '')
    .replace(/<radio(?=[\s>])/g, '<input type="radio"').replaceAll('</radio>', '')
    .replaceAll('/static/', '../../../miniprogram/static/')
  const filename = (variant || page.replaceAll('/', '-')) + '-' + key + '.html'
  fs.writeFileSync(path.join(out, filename), `<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${page} · ${key}</title><style>body{margin:0;font:14px "Microsoft YaHei",sans-serif}*{box-sizing:border-box}button,input,textarea{font:inherit}block,checkbox-group,radio-group,picker{display:block}button{cursor:pointer}img{object-fit:contain;max-width:100%}img[mode=aspectFill]{object-fit:cover}img[mode=scaleToFill]{object-fit:fill}.theme-root{min-height:100vh}${css}</style>${html}<script>const r=document.querySelector('.theme-root');document.body.style.cssText=r.getAttribute('style');</script></html>`)
  const options = pages.map(p => `<option value="${p.path.replaceAll('/', '-')}">${p.style.navigationBarTitleText}</option>`).join('')
  const frames = [['neon','霓虹玻璃'],['terminal','赛博终端'],['bento','极光 Bento']].map(([k,n]) => `<section><h2>${n}</h2><iframe title="${n}" data-theme="${k}" src="pages-index-index-${k}.html"></iframe></section>`).join('')
  fs.writeFileSync(path.join(out, 'index.html'), `<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>小程序主题 · 全页面预览</title><style>body{margin:0;padding:28px;background:#e9eaf0;color:#282c3d;font:14px "Microsoft YaHei",sans-serif}h1{font-size:24px}h2{font-size:16px;font-weight:500}select{font:inherit;padding:10px;min-width:200px;margin:8px 0 20px}main{display:flex;gap:24px;flex-wrap:wrap}iframe{width:375px;height:760px;border:0;border-radius:20px;box-shadow:0 10px 30px #18223822}</style><h1>小程序 · 三套主题全页面对照</h1><p>真实组件渲染 · 示例数据 · 可滚动查看；微信原生导航栏以开发者工具为准。</p><label>选择页面 <select id="page">${options}<option value="history">历史支出导入</option></select></label><main>${frames}</main><script>const pick=document.querySelector('select');pick.onchange=e=>document.querySelectorAll('iframe').forEach(f=>f.src=e.target.value+'-'+f.dataset.theme+'.html');const initial=new URLSearchParams(location.search).get('page');if(initial&&[...pick.options].some(o=>o.value===initial)){pick.value=initial;pick.onchange({target:pick})}</script></html>`)
}
