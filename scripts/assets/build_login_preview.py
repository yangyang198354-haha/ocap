"""Generate three review samples from the miniapp's real template and CSS."""
from pathlib import Path
import re
from html import escape

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'project_workspace/login_refresh/previews'
OUT.mkdir(parents=True, exist_ok=True)
app = (ROOT / 'miniprogram/App.vue').read_text(encoding='utf-8').split('<style>')[1].split('</style>')[0]
app = re.sub(r'@import[^;]+;', '', app)
css = app + (ROOT / 'miniprogram/pages/login/login-aligned.css').read_text(encoding='utf-8')
# Every phone sample is rendered at a 375px content width (750rpx).
css = re.sub(r'([\d.]+)rpx', lambda m: f'{float(m[1])/2:g}px', css)
css += '\n.login-scene{object-fit:cover;object-position:center bottom}.login-leaf,.login-wordmark{object-fit:contain}.field{width:100%;font:inherit}.row .field{width:0}.login-card .row:first-child{flex-wrap:nowrap}.login-card .row:first-child .btn{flex:1}.login-card>.btn{width:100%}.login-console span{display:block;font-size:10px;line-height:1.8;color:var(--login-accent)}button{cursor:pointer}.auth-brand{display:none}*{box-sizing:border-box}'
css += '\n.login-scene{pointer-events:none}.login-aligned .login-scene{max-height:100%}.login-aligned{overflow:hidden}'
css += '\n.login-check input[type="checkbox"]{width:16px;height:16px;margin:0 8px 0 0;accent-color:var(--login-accent);flex:none}.login-options label{cursor:pointer}.login-privacy-row>div{display:block}'
template = (ROOT / 'miniprogram/pages/login/index.vue').read_text(encoding='utf-8').split('<template>')[1].split('<script setup>')[0]
template = template[:template.rfind('</template>')]
template = re.sub(r'<ThemeRoot[^>]*>', '', template).replace('</ThemeRoot>', '')
for key, title in [('bento','01 · 浅色极光'),('neon','02 · 霓虹玻璃'),('terminal','03 · 赛博终端')]:
    s = template.replace("{{ '>' }}", "&gt;")
    s = re.sub(r'<template v-else>.*?</template>', '', s, flags=re.S)
    s = s.replace('<template v-if="mode === \'code\'">','').replace('</template>','')
    if key != 'terminal':
        s = re.sub(r'<view v-if="terminal".*?</view>', '', s, flags=re.S)
    for expr, val in [
        ("{{ terminal ? 'COMMUNITY ACCESS TERMINAL' : 'A CONNECTED COMMUNITY' }}", 'COMMUNITY ACCESS TERMINAL' if key=='terminal' else 'A CONNECTED COMMUNITY'),
        ("{{ terminal ? 'IDENTITY VERIFICATION' : 'WELCOME TO CYBER MAPLE' }}", 'IDENTITY VERIFICATION' if key=='terminal' else 'WELCOME TO CYBER MAPLE'),
        ("{{ terminal ? '欢迎接入' : '欢迎回家' }}", '欢迎接入' if key=='terminal' else '欢迎回家'),
        ("{{ terminal ? '验证身份，连接你的社区空间。' : '登录你的社区，连接每一份关心。' }}", '验证身份，连接你的社区空间。' if key=='terminal' else '登录你的社区，连接每一份关心。'),
        ('{{ left ? `${left}s` : \'获取验证码\' }}','获取验证码')]:
        s=s.replace(expr,val)
    s=s.replace(':class="`login-${themeStore.current}`"', '').replace('auth-page login-aligned', f'auth-page login-aligned login-{key}')
    s=re.sub(r':src="`/static/login/\$\{themeStore.current\}-(.*?)`"',lambda m: f'src="../../../miniprogram/static/login/{key}-{m[1]}"',s)
    s=s.replace('src="/static/login/', 'src="../../../miniprogram/static/login/')
    s=s.replace('class="login-tab"', 'class="login-tab is-active"', 1)
    s=s.replace(":aria-selected=\"mode === 'code'\"", 'aria-selected="true"').replace(":aria-selected=\"mode === 'password'\"", 'aria-selected="false"')
    s=re.sub(r' :(?:class|disabled|aria-pressed|checked|aria-labelledby)="[^"]*"','',s)
    s=re.sub(r' (?:v-model|v-if|@click|@change)="[^"]*"','',s)
    s=s.replace('<checkbox-group', '<div').replace('</checkbox-group>', '</div>')
    s=s.replace('<checkbox ', '<input type="checkbox" ')
    s=s.replace('<view','<div').replace('</view>','</div>').replace('<text','<span').replace('</text>','</span>').replace('<image','<img')
    s=re.sub(r'([\d.]+)rpx',lambda m:f'{float(m[1])/2:g}px',s)
    s=re.sub(r'<button class="btn btn--compact"([^>]*)>密码登录', r'<button class="btn btn--compact btn--secondary"\1>密码登录', s)
    s=s.replace('class="login-console"', 'class="login-console"')
    script="""<script>document.querySelectorAll('button').forEach(b=>b.onclick=()=>{if(b.getAttribute('role')==='tab'){document.querySelectorAll('[role=tab]').forEach(t=>{t.classList.toggle('is-active',t===b);t.setAttribute('aria-selected',String(t===b))});const p=document.querySelector('#login-panel');p.setAttribute('aria-labelledby',b.id);p.innerHTML=b.id.endsWith('password')?'<input class="field" placeholder="账号 / 手机号" style="margin-bottom:8px"><input class="field" type="password" placeholder="密码">':'<input class="field" placeholder="手机号" style="margin-bottom:8px"><div class="row"><input class="field" placeholder="验证码" style="flex:1"><button class="btn btn--compact btn--secondary">获取验证码</button></div>';return}if(b.classList.contains('login-privacy-link')){location.href='privacy.html';return}const msg=document.querySelector('.preview-feedback');msg.textContent=b.textContent==='微信一键登录'?'微信一键登录 · 请在微信小程序体验':b.textContent==='获取验证码'?'验证码发送效果预览':'视觉样板 · 未连接登录服务';});</script>"""
    html=f'<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} · 小程序登录样板</title><style>body{{margin:0;font:14px "Microsoft YaHei",sans-serif}}{css}.preview-feedback{{position:absolute;bottom:12px;left:24px;right:24px;font-size:12px;color:var(--login-muted)}}</style>{s}{script}</html>'
    html=html.replace('</div>\n  \n', '<div class="preview-feedback" aria-live="polite"></div></div>\n')
    (OUT / f'{key}.html').write_text(html,encoding='utf-8')
privacy_source = (ROOT / 'miniprogram/utils/privacy.js').read_text(encoding='utf-8')
sections = re.findall(r"title: '([^']+)', text: '([^']+)'", privacy_source)
policy = ''.join(f'<section><h2>{escape(title)}</h2><p>{escape(text)}</p></section>' for title, text in sections)
(OUT / 'privacy.html').write_text(f'<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>隐私保护指引</title><style>body{{margin:0;padding:24px;font:14px/1.9 "Microsoft YaHei",sans-serif;color:#282c3d;background:#f4f4fa}}h1{{font-size:24px}}h2{{font-size:17px}}section{{margin:20px 0}}button{{padding:10px 24px}}</style><h1>隐私保护指引</h1><p>赛博红枫 · 版本 2027-01-02</p>{policy}<button onclick="history.back()">返回</button></html>', encoding='utf-8')
gallery=''.join(f'<section><h2>{t}</h2><iframe title="{t}" src="{k}.html"></iframe></section>' for k,t in [('bento','01 浅色极光'),('neon','02 霓虹玻璃'),('terminal','03 赛博终端')])
(OUT / 'index.html').write_text(f'<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>小程序登录 · 三套视觉样板</title><style>body{{margin:0;padding:32px;background:#e9eaf0;font:14px "Microsoft YaHei",sans-serif;color:#252939}}h1{{font-size:24px;margin:0 0 8px}}p{{color:#646a7d;margin:0 0 24px}}main{{display:flex;gap:24px;flex-wrap:wrap}}h2{{font-size:16px;font-weight:500;margin:0 0 12px}}iframe{{width:375px;height:680px;border:0;border-radius:24px;box-shadow:0 12px 35px #18223820;background:#fff}}</style><h1>小程序登录 · 三套视觉样板</h1><p>对齐 Web 窄屏品牌视觉 · 保留微信一键登录 · 邮箱用于找回密码</p><main>{gallery}</main></html>',encoding='utf-8')
