const palette={neon:['#54edff','#c577ff','#baffff','#372083'],bento:['#5864ff','#b18aff','#b9edff','#4020a0'],terminal:['#ceff42','#83be32','#efffa1','#364910']}
const {sin,cos,PI,pow,abs}=Math, tau=2*PI
function rng(seed){return ()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296)}
const rand=rng(731), field=Array.from({length:650},()=>[rand(),rand(),rand(),rand()])

const speeds = { idle: .045, thinking: 5.8, speaking: 2.1 }
const webSpeeds = { idle: 1.25, thinking: 3.6, speaking: 2.35 }

export const cyberPixelRatio = dpr => Math.min((dpr || 1) * 1.35, 2.5)

// WeChat exposes animation frames on the canvas node, browsers on window.
export function createCyberMotion(canvas, small, { web = false, sidebar = false, mobile = false } = {}) {
  const enhanced = web || mobile
  const rates = enhanced ? webSpeeds : speeds
  const ctx = canvas.getContext('2d')
  const host = canvas.requestAnimationFrame ? canvas : typeof window !== 'undefined' ? window : null
  const request = host?.requestAnimationFrame?.bind(host) || (fn => setTimeout(fn, 1000 / 60))
  const cancel = host?.cancelAnimationFrame?.bind(host) || clearTimeout
  let frame, last, clock = 0, flow = 0, speed = rates.idle, answerTime = 0
  let state = 'idle', theme = 'bento', moving = false
  let chargeLevel = 0, chargeHold = 0, dischargeAge = 0

  function paint() {
    const now = Date.now()
    // Keep motion tied to elapsed time, including on slower devices.
    if (last != null && now - last < (mobile ? 30 : 15)) {
      frame = request(paint)
      return
    }
    const dt = last == null ? 0 : Math.min(.1, (now - last) / 1000)
    last = now
    clock += dt
    // Finish the first absorption and discharge even when the stream is very short.
    if (answerTime > 0) answerTime += dt
    if (state !== 'speaking' && answerTime >= 1.8) answerTime = 0
    const answering = moving && answerTime > 0
    const phase = answering ? 'speaking' : state
    chargeHold = Math.max(0, chargeHold - dt)
    if (dischargeAge > 0) {
      dischargeAge += dt
      if (dischargeAge >= 1) dischargeAge = 0
    }
    if (!chargeHold && !dischargeAge) chargeLevel = Math.max(0, chargeLevel - dt * .48)
    const targetSpeed = rates[phase] + chargeLevel * 8
    speed += (targetSpeed - speed) * (1 - Math.exp(-dt * (chargeLevel ? 6 : 3)))
    flow += dt * speed
    draw(ctx, canvas.width, canvas.height, small, theme, {
      t: clock, u: flow, state: phase, answering, answerTime, dischargeAge, enhanced, mobile, sidebar: web && sidebar
    })
    if (moving) frame = request(paint)
  }

  function stop() {
    moving = false
    if (frame != null) cancel(frame)
    frame = last = undefined
    chargeLevel = chargeHold = dischargeAge = 0
  }

  function update(key, next, animate) {
    stop()
    theme = key
    moving = animate
    if (next === 'speaking' && state !== next) answerTime = .01
    if (next === 'thinking' || !animate) answerTime = 0
    state = next
    paint()
  }

  function charge() {
    if (!moving || state !== 'idle') return
    chargeLevel = Math.min(1, chargeLevel + .25)
    chargeHold = 1.15
    if (chargeLevel === 1 && !dischargeAge) dischargeAge = .01
  }

  return { update, stop, charge }
}

function draw(c, W, H, small, key, { t, u, state, answering, answerTime, dischargeAge, enhanced, mobile, sidebar }) {
 const compact = enhanced && small
 const scale = small ? Math.min(W/490,H/320) : Math.min(W/690,H/360)
 const [a,b,s,v] = palette[key] || palette.bento
 const light = key === 'bento', term = key === 'terminal'
 const aurora = enhanced && light
 const age = dischargeAge || answerTime % 2.8 - .8
 const energy = (answering || dischargeAge > 0) && age >= 0 && age < 1 ? sin(PI * pow(age,.62)) ** 2 : 0
 c.save()
 c.clearRect(0,0,W,H)
 c.translate(W/2,H/2)
 c.scale(scale,scale)
 function line(points,color,width,alpha=1){
  c.globalAlpha=alpha;c.strokeStyle=color;c.lineWidth=small?width*1.35:width;c.beginPath()
  c.moveTo(points[0],points[1])
  for(let i=2;i<points.length;i+=2)c.lineTo(points[i],points[i+1])
  c.stroke()
 }
 function oval(x,y,r,ry,color,width,alpha=1,start=0,end=tau){
  c.beginPath()
  if(r===ry) c.arc(x,y,r,start,end)
  else if(c.ellipse) c.ellipse(x,y,r,ry,0,start,end)
  else {
   c.save();c.translate(x,y);c.scale(r,ry);c.arc(0,0,1,start,end);c.restore()
  }
  c.globalAlpha=alpha
  if(width){c.strokeStyle=color;c.lineWidth=small?Math.max(1.75,width):width;c.stroke()}else{c.fillStyle=color;c.fill()}
 }
 function glow(x,y,r,color,alpha,ratio=1){
  c.save();c.translate(x,y);c.scale(1,ratio)
  const g=c.createRadialGradient(0,0,0,0,0,r);g.addColorStop(0,color);g.addColorStop(.4,color+'68');g.addColorStop(1,color+'00')
  oval(0,0,r,r,g,0,alpha);c.restore()
 }
 c.lineCap='round'
 glow(0,0,small?150:185,b,(light?.26:.42)+(state==='idle' ? .025 : .1)*sin(state==='idle' ? .55*t : 2*t))
 if(!small){
  for(let i=0;i<(mobile?360:field.length);i++){
   const [x,y,z,q]=field[i]
   const X=(x-.5)*760,Y=(y-.5)*338,fade=(1-(X/380)**2)*(1-(Y/169)**2)
   oval(X,Y,.26+z*.84,.26+z*.84,q>.5?a:b,0,fade*(.43+.24*sin(u*.85+q*80)))
  }
  c.save();c.rotate(-u*.32)
  for(let i=0;i<96;i++){
   c.rotate(tau/96);const major=i%12===0
   line([120,0,major?130:123,0],a,major?1.8:1,major?.72:.36)
  }
  c.setLineDash?.([31,8,2,7,65,21]);oval(0,0,110,110,a,.8,.42);c.restore()
 }
 if(answering || dischargeAge > 0){
  const k=energy?age:(answerTime*1.05)%1
  oval(0,0,73+k*94,73+k*94,a,small?5:1.4,(1-k)*.67)
  glow(0,0,170,a,energy*.32)
 }
 c.rotate(-PI/9+.015*sin(u*.42))
 if(!light)c.globalCompositeOperation='lighter'
 // Matter follows curved paths, speeding up as it approaches the photon ring.
 if(sidebar){
  // Stagger the infall so the outer field stays populated even when several
  // heads disappear behind the core. The tails accelerate along the same path.
  const count=20
  for(let i=0;i<count;i++){
   const [,y,z,q]=field[i]
   const p=(i/count+u*.36)%1
   // Golden-angle spacing keeps consecutive arrivals on different sides.
   const start=i*2.39996323+q*.32+u*.21
   const col=light ? (i%2?'#2544d9':'#7929c7') : (i%2?a:b)
   const size=4.2+3.4*z
   const alpha=Math.min(1,p*9,(1-p)*9)
   const trail=[]
   for(let j=0;j<=10;j++){
    const k=Math.max(0,p-j*(.009+.005*y))
    const radius=1-k**1.6
    const angle=start+1.55*k+3.6*k*k
    trail.push((65+166*radius)*cos(angle),(65+(54+23*y)*radius)*sin(angle))
   }
   line(trail,col,size*.52,alpha*.42)
   line(trail.slice(0,10),col,size*.8,alpha*.86)
   const [headX,headY]=trail
   glow(headX,headY,size*3,col,alpha*.72)
   oval(headX,headY,size,size,light?col:s,0,alpha)
   if(z>.55)oval(headX,headY,size*.42,size*.42,'#ffffff',0,alpha)
  }
 }else if(enhanced){
  // Sample each tail on the same spiral as its head. Keep the flow continuous
  // across state changes and let the opaque core hide the inner ends.
  const count = mobile ? (small ? 12 : 36) : (small ? 8 : 48)
  for(let i=0;i<count;i++){
   const [x,y,z,q]=field[i]
   const p=(x+u*(.23+.14*z))%1
   const size=small ? 4+3*z : mobile ? 2+2.4*z : 1.5+2.1*z
   const col=mobile && light ? (i%2?'#2945ce':'#7929c7') : (i%2?a:b)
   const alpha=Math.min(1,p*6)*(light?.88:.98)*(mobile?Math.min(1,(1-p)*12):1)
   const trail=[]
   for(let j=0;j<=10;j++){
    const k=Math.max(0,p-j*(.005+.006*y))
    const radius=1-k**1.55
    const angle=q*tau+1.25*k+3.2*k*k
    trail.push((53+(small?161:250)*radius)*cos(angle),
               (53+(38+61*y)*radius)*sin(angle))
   }
   line(trail,col,size*.85,alpha*.38)
   line(trail.slice(0,8),col,size,alpha*.84)
   glow(trail[0],trail[1],size*3.6,col,alpha*.72)
   oval(trail[0],trail[1],size,size,mobile&&light?col:light?v:s,0,alpha)
   if(mobile && light && z>.5)oval(trail[0],trail[1],size*.45,size*.45,'#ffffff',0,alpha)
  }
 }else if(answering)for(let i=0;i<(small?22:194);i++){
  const [x,y,z,q]=field[i],p=(x+answerTime*(.32+.34*z))%1
  const trail=[],len=.014+q**5*.094
  for(let j=0;j<=7;j++){
   const k=Math.max(0,p-len*j/7),r=65+(130+110*y)*(1-k**1.65),angle=q*tau+3.4*k*k+u*.13
   trail.push(r*cos(angle),(65+(r-65)*(.16+.27*z))*sin(angle))
  }
  const opacity=Math.min(1,p*5,(1-p)*12)*(.28+.7*y),col=i%3?a:b
  line(trail,col,small?3:.45+1.25*z,opacity*.8)
  if(i%4===0){
   glow(trail[0],trail[1],8,col,opacity*.8)
   oval(trail[0],trail[1],1.6,1.3,light?v:s,0,opacity)
  }
 }
 const spectrum=c.createLinearGradient(-219,0,219,0)
 ;[b,a,light?a:s,light?v:'#ffffff',b,a,b].forEach((col,i)=>spectrum.addColorStop(i/6,col))
 glow(-65,0,210,a,.66,.23);glow(74,0,206,b,.72,.24)
 if(sidebar){
  // Separate the orbit markers from the smaller infalling particles.
  for(let i=0;i<3;i++){
   const r=149+i*40, ry=27+i*33
   const ink=light ? (i===1?'#7122c6':'#203bcc') : (i===1?b:a)
   const angle=u*(2.2-i*.4)+i*2.25+.62
   const x=r*cos(angle), y=ry*sin(angle)
   oval(0,0,r,ry,ink,4,light?.49:.42)
   oval(0,0,r,ry,ink,4,.68,angle-1.3,angle-1.12)
   oval(0,0,r,ry,ink,6,.76,angle-1,angle)
   oval(0,0,r,ry,ink,9,1,angle-.46,angle)
   glow(x,y,27,ink,.85)
   oval(x,y,11,11,ink,0)
   oval(x,y,5.8,5.8,'#ffffff',0)
  }
 }else if(aurora){
  // On white, make the moving part darker than the guide. Each successive
  // section of the wake is shorter, thicker and closer to the head.
  const lanes = small ? 2 : 3
  for(let i=0;i<lanes;i++){
   const r=small ? 167+i*54 : 158+i*56
   const ry=small ? 28+i*28 : 27+i*28
   const ink=i%2 ? '#7625ce' : '#263bcc'
   const angle=u*(1.85-i*.32)+i*2.24+.45
   const x=r*cos(angle), y=ry*sin(angle)
   const width=small ? 9 : mobile ? 6 : 5
   oval(0,0,r,ry,ink,width*(mobile?.55:.4),mobile?.4:.22)
   oval(0,0,r,ry,ink,width*.5,.38,angle-1.12,angle-.96)
   oval(0,0,r,ry,ink,width*.6,.46,angle-.86,angle)
   oval(0,0,r,ry,ink,width,.85,angle-.52,angle)
   oval(0,0,r,ry,ink,width*1.3,1,angle-.19,angle)
   glow(x,y,width*4,ink,.72)
   oval(x,y,width*1.35,width*1.35,ink,0)
   oval(x,y,width*.68,width*.68,'#ffffff',0)
  }
 }else if(enhanced){
  // Leave clear gaps between lanes even at the smallest welcome size.
  for(let i=0;i<(small?2:4);i++){
   const r=small?171+i*52:148+i*40
   const ry=small?24+i*24:21+i*17
   const angle=u*(1.65-i*.27)+i*2.24
   const col=i%2?b:a
   oval(0,0,r,ry,col,small?4:1.9,light?.54:.48)
   oval(0,0,r,ry,spectrum,small?7:3.6,.94,angle-.82,angle)
   const x=r*cos(angle),y=ry*sin(angle)
   glow(x,y,small?23:15,col,.95)
   oval(x,y,small?7:4,small?7:4,light?v:'#ffffff',0)
  }
 }
 for(let i=0;i<(compact?0:12);i+=enhanced?4:1){
  const r=142+i*7.9
  c.lineDashOffset=-u*(44+i*4);c.setLineDash?.([45+i*6,7,18,3,83,12])
  oval(0,0,r,12+i*2.15,spectrum,i%4?.68:1.5,.58-i*.022)
 }
 c.setLineDash?.([])
 for(let i=0;i<(compact?0:enhanced?20:48);i++){
  const [x,y,z]=field[i],r=122+104*x,angle=u*(.7+y)+i*2.4
  oval(0,0,r,16+18*x,i%2?a:b,.5+z*2,.68,angle,angle+.04+.36*z)
 }
 c.globalCompositeOperation='source-over'
 if(compact){
  const zoom=sidebar?1.06:1.22
  c.save();c.scale(zoom,zoom)
 }
 glow(0,0,102,a,.88)
 const core=c.createRadialGradient(-7,8,8,0,0,70)
 core.addColorStop(0,'#02030a');core.addColorStop(.68,'#040412');core.addColorStop(.88,v);core.addColorStop(1,a)
 oval(0,0,69,69,core,0);oval(0,0,69,69,spectrum,small?6:2.5)
 oval(0,0,compact?57:61,compact?57:61,b,compact?4:1.25,.78)
 if(compact)c.restore()
 if(!light)c.globalCompositeOperation='lighter'
 // Lensed rear arc and foreground accretion stream.
 for(let j=0;j<2;j++){
  c.beginPath()
  if(j){
   c.moveTo(-223,0)
   c.quadraticCurveTo(-130,-6,-60,15)
   c.quadraticCurveTo(0,34,60,15)
   c.quadraticCurveTo(130,-6,223,0)
  }else{
   c.moveTo(-226,0)
   c.quadraticCurveTo(-105,6,-66,-32)
   const peak=sidebar?-89:compact?-102:-83
   c.bezierCurveTo(-36,peak,36,peak,66,-32)
   c.quadraticCurveTo(105,6,226,0)
  }
  c.strokeStyle=spectrum
  for(const [width,alpha] of [[26,.12],[14,.25],[7,.48],[3,1]]){
   c.lineWidth=width;c.globalAlpha=alpha;c.stroke()
  }
  c.strokeStyle='#ffffff';c.globalAlpha=.95;c.lineWidth=compact?6:small?3:1.6;c.stroke()
  if(aurora){
   // The far edge travels right and the near edge left on the same disk.
   c.save()
   c.setLineDash?.([32,12,6,94,57,106])
   c.lineDashOffset=(j?1:-1)*u*210
   const stream=c.createLinearGradient(-110,0,110,0)
   const edge=j?'#3120ac':'#632acc'
   stream.addColorStop(0,edge)
   stream.addColorStop(.3,mobile?'#37a9d8':'#83faff')
   stream.addColorStop(.7,mobile?'#37a9d8':'#83faff')
   stream.addColorStop(1,edge)
   c.strokeStyle=stream
   c.lineWidth=compact?8:4.5
   c.stroke()
   c.restore()
  }
 }
 for(let i=0;i<(compact?0:14);i++){
  const z=field[i][1],start=(u*(.48+z)+i*.76)%2.9
  oval(0,0,175+z*46,24+z*17,spectrum,.8+z*.6,.72,start,Math.min(PI,start+.9))
 }
 for(let i=0;i<(compact?0:7);i++){
  const k=(i*1.75+u*(.38+i*.04))%PI,x=cos(k)*(154+i*9),y=sin(k)*(26+i*2)
  glow(x,y,16,i%2?a:b,.86);oval(x,y,2,1.7,'#ffffff',0)
 }
 if(term){let y=44*sin(1.1*u);for(let i=-1;i<=1;i++)line([-36,y+3*i,36,y+3*i],a,1,.46)}
 if(energy>.005){
  const random=rng(74+Math.floor(age*8)),reach=Math.min(1,age*5)
  function bolt(x,y,X,Y,branch){
   const points=[x,y],n=branch?8:18
   for(let j=1;j<=n;j++){
    const f=j/n,px=x+(X-x)*f+(random()-.5)*(branch?9:22),py=y+(Y-y)*f+(random()-.5)*(branch?12:26)
    points.push(px,py)
    if(!branch&&j%5===0)bolt(px,py,px+(X-x)*.24+(random()-.5)*65,py+(random()-.5)*94,true)
   }
   const layers=mobile&&light?[[16,.22,'#8150dd'],[7,.64,'#2945ce'],[3.4,1,'#4822a5'],[1.2,.9,'#ffffff']]:[[13,.16,b],[6,.48,a],[2.2,1,light?v:'#ffffff']]
   for(const [width,alpha,col] of layers)line(points,col,width*(branch?.48:1),energy*alpha)
  }
  for(const theta of [-1.12,2.06,.27,3.52]){
   const R=66+reach*(abs(cos(theta))>.8?169:91)
   bolt(66*cos(theta),66*sin(theta),R*cos(theta+.12),R*sin(theta+.12),false)
  }
 }
 c.restore()
}
