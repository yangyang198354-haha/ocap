const $ = selector => document.querySelector(selector)
const icons = {
  phone:'M7 2h10q2 0 2 2v16q0 2-2 2H7q-2 0-2-2V4q0-2 2-2Zm4 17h2',
  home:'M3 10 12 3l9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1Z',
  wallet:'M20 8V5a1 1 0 0 0-1-1H5a2 2 0 0 0 0 4h15a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H5a2 2 0 0 1-2-2V6m18 6h-5a2 2 0 0 0 0 4h5',
  news:'M3 4h15v14a2 2 0 0 0 4 0V8m-2 12H5a2 2 0 0 1-2-2V4M7 8h7m-7 4h7m-7 4h4',
  doc:'M5 3h10l4 4v14H5Zm9 0v5h5M8 12h8m-8 4h6',
  vote:'M5 3h14a2 2 0 0 1 2 2v11a2 2 0 0 1-2 2h-8l-6 4v-4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2Zm3 10V9m4 4V7m4 6v-2',
  building:'M3 21h18m-16 0V4h10v17m0-12h5v12M8 8h.6m3 0h.6M8 12h.6m3 0h.6M9 21v-5h2v5',
  people:'M15 20v-1a6 6 0 0 0-12 0v1M9 3a4 4 0 1 0 0 8 4 4 0 1 0 0-8Zm7 1a3.5 3.5 0 0 1 0 7m1 3q5 1 5 6',
  user:'M4 21a8 7 0 0 1 16 0M12 3a4.5 4.5 0 1 0 0 9 4.5 4.5 0 1 0 0-9Z',
  settings:'m10 2-1 2.5L6 5 4 4.8 2 9l2 2v2l-2 2 2 4 3-.5 2 1 1 2.5h4l1-2.5 2-1 3 .5 2-4-2-2v-2l2-2-2-4-3 .5-2-1L14 2Zm2 6.5a3.5 3.5 0 1 0 0 7 3.5 3.5 0 1 0 0-7',
  out:'M5 19 19 5H7m12 0v12',in:'M19 5 5 19h12M5 19V7',
  menu:'M4 3h16q1 0 1 1v16q0 1-1 1H4q-1 0-1-1V4q0-1 1-1Zm5 0v18m7-12-3 3 3 3',
  palette:'M12 2a10 10 0 1 0 0 20q3 0 2-3t3-3q5 0 5-5a10 9 0 0 0-10-9ZM7 9h.4m4-3h.4m4 2h.4M6 14h.4',
  bell:'M4 17q2-3 2-8a6 6 0 0 1 12 0q0 5 2 8ZM10 21h4',
  down:'m6 9 6 6 6-6',right:'m9 6 6 6-6 6',close:'m5 5 14 14M19 5 5 19',
  calendar:'M5 5h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7q0-2 2-2Zm2-3v6m10-6v6M3 11h18',
  sun:'M12 7a5 5 0 1 0 0 10 5 5 0 1 0 0-10ZM12 1v2m0 18v2M1 12h2m18 0h2M4 4l1.5 1.5m13 13L20 20M4 20l1.5-1.5m13-13L20 4',
  pin:'M12 22S4 14 4 9a8 8 0 0 1 16 0q0 5-8 13Zm0-16a3 3 0 1 0 0 6 3 3 0 0 0 0-6',
  clock:'M12 2a10 10 0 1 0 0 20 10 10 0 1 0 0-20ZM12 6v6l4 2',
  check:'M12 2 4 5v6q0 7 8 11 8-4 8-11V5Zm-4 9 3 3 5-5',
  orbit:'M5 11a7 7 0 0 1 13-3M19 13a7 7 0 0 1-13 3M5 12q-4 3-3 4c2 3 21-5 20-8q-.4-1.6-5-.8'
}
const icon = name => '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+icons[name]+'"/></svg>'
document.querySelectorAll('[data-i]').forEach(node=>node.innerHTML=icon(node.dataset.i))
$('#mobileBrand').append($('.brand').cloneNode(true))
// 固定星尘的相对位置，换肤时只变光色。
const dust = $('.singularity .dust')
for(let i=0;i<80;i++){
  const angle=i*2.39996, radius=25+(i*17%22)
  const star=document.createElementNS('http://www.w3.org/2000/svg','circle')
  star.setAttribute('cx',radius*Math.cos(angle))
  star.setAttribute('cy',radius*Math.sin(angle))
  star.setAttribute('r',i%11===0?1.15:.55)
  star.setAttribute('opacity',.36+(i%6)/9)
  dust.append(star)
}
const items = {
  news:[
    ['地下车库照明改造施工通知','通知公告','12月14日','garage','12 月 16 日至 18 日，地下车库将分区更换节能灯具。施工时段为每天 9:00 至 17:00，请留意现场指引，减速通行。'],
    ['红枫岭冬季绿化养护工作安排','小区动态','12月12日','garden','本周将对中心花园及步道两侧的乔木进行修枝，并补种草坪。养护期间，请绕行临时围挡。'],
    ['2026 年 11 月公共收益收支情况公示','财务公示','12月10日','finance','11 月公共收益收支明细已整理完成。业主可在财务公开中查阅分项明细，也可预约到业委会办公室查看原始票据。'],
    ['关于 3 栋电梯例行维保的通知','通知公告','12月08日','neon','12 月 9 日上午 10:00 至 11:30，两部电梯将交替进行保养。']
  ],
  decisions:[
    ['关于增设非机动车充电棚的决议','业委会决议','12月13日','finance','同意在东门非机动车停放区增设充电棚，施工计划将另行公示。'],
    ['关于中心花园步道修缮的决议','业主代表决议','12月09日','garden','同意分段修缮中心花园步道，优先处理积水及破损路段。'],
    ['关于更新小区门禁设备的决议','业委会决议','12月05日','garage','同意更新南门门禁设备，并保留原有门卡通行方式。']
  ]
}
function feed(key){
  document.querySelectorAll('[data-tab]').forEach(el=>el.setAttribute('aria-pressed',el.dataset.tab===key))
  $('#allNews').dataset.act=key
  $('#stories').innerHTML=items[key].slice(0,3).map(([title,type,date],i)=>
    '<button class="story" data-act="'+key+'-'+i+'"><canvas width="344" height="200"></canvas><div><strong>'+title+
    '</strong><small><span style="--tag:var(--'+['pop','ac','alt'][i]+')">'+type+'</span>'+date+
    '</small></div><i>'+icon('right')+'</i></button>').join('')
  document.querySelectorAll('.story canvas').forEach((el,i)=>cover(el,items[key][i][3]))
}
const periodData=[
  [299600,301720,304000,303340,306500,309880,308120,312301,310520,312301,316702,315090,318670,317510,314090,314210,312301.32,314801,319890,318210,322056,321004,322990,325001,324352,323040,323570,326080,325540,328560.82],
  [325001,324352,323040,323570,326080,325540,328560.82]
]
let period=0
function chart(){
  const data=periodData[period], dates=data.map((_,i)=>new Date(2026,11,15-data.length+i).toLocaleDateString('zh-CN',{month:'2-digit',day:'2-digit'}))
  const min=Math.min(...data),max=Math.max(...data)
  const points=data.map((v,i)=>[400*i/(data.length-1),72-(v-min)/(max-min)*62])
  let path='M'+points[0]
  points.slice(1).forEach(([x,y],i)=>{
    const [a,b]=points[i],mid=(a+x)/2
    path+=document.documentElement.dataset.theme==='terminal'?'L'+x+','+y:'C'+[mid,b,mid,y,x,y]
  })
  const box=$('#chart')
  $('#period').innerHTML=(period?'近 7 天':'近 30 天')+'<i>'+icon('down')+'</i>'
  box.innerHTML='<svg viewBox="0 0 400 90" preserveAspectRatio="none" role="img" aria-label="账户余额趋势，期末 328560.82 元">'+
    '<defs><linearGradient id="tint" x2="0" y2="1"><stop stop-color="var(--ac)" stop-opacity=".33"/><stop offset="1" stop-color="var(--ac)" stop-opacity="0"/></linearGradient></defs>'+
    '<path d="M0 10H400M0 45H400M0 80H400" stroke="var(--line)" stroke-dasharray="4 5"/>'+
    '<path d="'+path+'V90H0Z" fill="url(#tint)"/><path d="'+path+'" stroke="var(--ac)" stroke-width="2.6" fill="none" vector-effect="non-scaling-stroke"/>'+
    '<circle cx="400" cy="10" r="8" fill="var(--ac)" opacity=".18"/><circle cx="400" cy="10" r="4" fill="var(--ac)"/></svg>'+
    '<div class="axis">'+Array.from({length:period?4:5},(_,i)=>'<span>'+dates[Math.round(i*(period?2:7.25))]+'</span>').join('')+'</div><output hidden></output>'
  box.onpointermove=e=>{
    const f=Math.max(0,Math.min(1,(e.clientX-box.getBoundingClientRect().left)/box.clientWidth))
    const i=Math.round(f*(data.length-1)),out=box.querySelector('output')
    out.hidden=false;out.textContent=dates[i]+'　¥ '+data[i].toLocaleString('zh-CN',{minimumFractionDigits:2})
    out.style.left=Math.min(f*box.clientWidth,box.clientWidth-out.offsetWidth)+'px'
  }
  box.onpointerleave=()=>box.querySelector('output').hidden=true
}
$('#period').onclick=()=>{period=1-period;chart()}
const modal=$('dialog')
function show(title,html){
  $('#modalName').textContent=title
  $('#content').innerHTML=html
  if(!modal.open)modal.showModal()
  modal.scrollTop=0
}
function row(title,act,detail=''){
  return '<button class="row" data-act="'+act+'">'+title+'<small>'+detail+'　›</small></button>'
}
function primary(title,act){
  return '<button class="primary" data-act="'+act+'">'+title+'</button>'
}
let choice=''
function poll(){
  const n=choice?329:328
  const ratio=(n/500*100).toFixed(1)+'%'
  $('#count').innerHTML='已参与 '+n+' / 500 户<b>'+ratio+'</b>'
  $('.bar div').style.width=ratio
  $('#joinBtn').innerHTML=(choice?'已参与':'立即参与')+'<i>'+icon('out')+'</i>'
}
function theme(key){
  if(!['terminal','neon','bento'].includes(key))key='neon'
  document.documentElement.dataset.theme=key
  document.querySelectorAll('[data-theme-key]').forEach(el=>el.setAttribute('aria-pressed',el.dataset.themeKey===key))
  landscape($('#city'),key)
  chart()
}
const actions={
  menu(){
    document.body.classList.toggle(innerWidth<=1000?'open':'closed')
  },
  home(){modal.close();scrollTo({top:0,behavior:'smooth'})},
  close(){modal.close()},
  settings(){show('主题风格',$('header .themes').outerHTML)},
  phone(){
    show('手机预览','<iframe title="小屏主页" src="?theme='+document.documentElement.dataset.theme+'"></iframe>')
  },
  notices(){show('消息通知',row('1 条同住人申请待确认','people')+row(items.news[0][0],'news-0'))},
  profile(){show('林小枫 · 产权业主',row('房屋信息','house')+row('同住信息','people')+row('系统设置','settings'))},
  house(){show('我的房屋','<strong>红枫岭 · 3 栋 2 单元 1206 室</strong><p>产权业主　·　住宅　·　98.6 m²</p>'+row('待我确认的同住人申请','people','1 条'))},
  people(){show('待我确认的同住人申请','<strong>陈小禾</strong><p>申请同住于 3 栋 2 单元 1206 室<br>申请时间　12 月 13 日 18:20</p>'+primary('返回主页','home'))},
  cyber(){show('问问赛博','<p>你好，林小枫。你想了解小区的什么事？</p>'+row('车库照明改造什么时候开始？','news-0')+row('最近有哪些公开决议？','decisions')+row('这个月的公共收入是多少？','money'))},
  money(){show('财务报表','<p>启用账户合计</p><h2>¥ 328,560.82</h2><p>公共收益账户　　¥ 268,560.82<br>小区日常账户　　¥ 60,000.00</p>'+row('11 月公共收益收支情况公示','news-2'))},
  vote(){
    show('小区儿童活动区改造方案征集',choice?'<p>已参与本次模拟调查，你选择了「'+choice+'」。</p>'+primary('重新体验','reset'):
      '<p>你希望优先增加哪类设施？</p><form>'+['儿童攀爬架','遮阳休息区','弹性安全地垫'].map(v=>'<label><input type="radio" name="vote" value="'+v+'" required>'+v+'</label>').join('')+'<button class="primary">提交模拟意见</button></form>')
  },
  reset(){choice='';poll();actions.vote()}
}
modal.addEventListener('submit',e=>{
  e.preventDefault();choice=new FormData(e.target).get('vote');poll();actions.vote()
})
modal.addEventListener('click',e=>{if(e.target===modal) {
  const b=modal.getBoundingClientRect()
  if(e.clientX<b.left||e.clientX>b.right||e.clientY<b.top||e.clientY>b.bottom)modal.close()
}})
document.addEventListener('keydown',e=>{if(e.key==='Escape')document.body.classList.remove('open')})
document.addEventListener('click',e=>{
  const btn=e.target.closest('button')
  if(!btn)return
  const {act,tab,themeKey}=btn.dataset
  if(act!=='menu')document.body.classList.remove('open')
  if(themeKey){theme(themeKey);modal.close();return}
  if(tab){feed(tab);return}
  if(!act)return
  if(actions[act]){actions[act]();return}
  const [key,index]=act.split('-')
  if(!items[key])return
  if(index===undefined){
    show(key==='news'?'信息公开':'公开决议',items[key].map(([title,,date],i)=>row(title,key+'-'+i,date)).join(''))
  }else{
    const [title,type,date,art,text]=items[key][index]
    show(title,'<canvas width="800" height="500"></canvas><p>'+type+'　·　'+date+'</p><div>'+text+'</div>'+primary('返回列表',key))
    cover($('#content canvas'),art)
  }
})
theme(new URLSearchParams(location.search).get('theme'))
feed('news')
poll()
cover($('#avatar'),'avatar')
