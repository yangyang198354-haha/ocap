const palette={neon:['#54edff','#c577ff','#baffff','#372083'],bento:['#5864ff','#b18aff','#b9edff','#4020a0'],terminal:['#ceff42','#83be32','#efffa1','#364910']}
const {sin,cos,PI,pow,abs}=Math, tau=2*PI
function rng(seed){return ()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296)}
const rand=rng(731), field=Array.from({length:650},()=>[rand(),rand(),rand(),rand()])

const speeds = { idle: .045, thinking: 5.8, speaking: 2.1 }

export const cyberPixelRatio = dpr => Math.min((dpr || 1) * 1.35, 2.5)

// WeChat exposes animation frames on the canvas node, browsers on window.
export function createCyberMotion(canvas, small) {
  const ctx = canvas.getContext('2d')
  const host = canvas.requestAnimationFrame ? canvas : typeof window !== 'undefined' ? window : null
  const request = host?.requestAnimationFrame?.bind(host) || (fn => setTimeout(fn, 1000 / 60))
  const cancel = host?.cancelAnimationFrame?.bind(host) || clearTimeout
  let frame, last, clock = 0, flow = 0, speed = speeds.idle, answerTime = 0
  let state = 'idle', theme = 'bento', moving = false

  function paint() {
    const now = Date.now()
    // Keep motion tied to elapsed time, including on slower devices.
    if (last != null && now - last < 15) {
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
    speed += (speeds[phase] - speed) * (1 - Math.exp(-dt * 3))
    flow += dt * speed
    draw(ctx, canvas.width, canvas.height, small, theme, {
      t: clock, u: flow, state: phase, answering, answerTime
    })
    if (moving) frame = request(paint)
  }

  function stop() {
    moving = false
    if (frame != null) cancel(frame)
    frame = last = undefined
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

  return { update, stop }
}

function draw(c, W, H, small, key, { t, u, state, answering, answerTime }) {
 const scale = small ? Math.min(W/490,H/320) : Math.min(W/690,H/360)
 const [a,b,s,v] = palette[key] || palette.bento
 const light = key === 'bento', term = key === 'terminal'
 const age = answerTime % 2.8 - .8
 const energy = answering && age >= 0 && age < 1 ? sin(PI * pow(age,.62)) ** 2 : 0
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
  for(let i=0;i<field.length;i++){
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
 if(answering){
  const k=energy?age:(answerTime*1.05)%1
  oval(0,0,73+k*94,73+k*94,a,small?5:1.4,(1-k)*.67)
  glow(0,0,170,a,energy*.32)
 }
 c.rotate(-PI/9+.015*sin(u*.42))
 if(!light)c.globalCompositeOperation='lighter'
 // Matter follows curved paths, speeding up as it approaches the photon ring.
 if(answering)for(let i=0;i<(small?22:194);i++){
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
 for(let i=0;i<12;i++){
  const r=142+i*7.9
  c.lineDashOffset=-u*(44+i*4);c.setLineDash?.([45+i*6,7,18,3,83,12])
  oval(0,0,r,12+i*2.15,spectrum,i%4?.68:1.5,.58-i*.022)
 }
 c.setLineDash?.([])
 for(let i=0;i<48;i++){
  const [x,y,z]=field[i],r=122+104*x,angle=u*(.7+y)+i*2.4
  oval(0,0,r,16+18*x,i%2?a:b,.5+z*2,.68,angle,angle+.04+.36*z)
 }
 c.globalCompositeOperation='source-over'
 glow(0,0,102,a,.88)
 const core=c.createRadialGradient(-7,8,8,0,0,70)
 core.addColorStop(0,'#02030a');core.addColorStop(.68,'#040412');core.addColorStop(.88,v);core.addColorStop(1,a)
 oval(0,0,69,69,core,0);oval(0,0,69,69,spectrum,small?6:2.5)
 oval(0,0,61,61,b,1.25,.78)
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
   c.bezierCurveTo(-36,-83,36,-83,66,-32)
   c.quadraticCurveTo(105,6,226,0)
  }
  c.strokeStyle=spectrum
  for(const [width,alpha] of [[26,.12],[14,.25],[7,.48],[3,1]]){
   c.lineWidth=width;c.globalAlpha=alpha;c.stroke()
  }
  c.strokeStyle='#ffffff';c.globalAlpha=.95;c.lineWidth=small?3:1.6;c.stroke()
 }
 for(let i=0;i<14;i++){
  const z=field[i][1],start=(u*(.48+z)+i*.76)%2.9
  oval(0,0,175+z*46,24+z*17,spectrum,.8+z*.6,.72,start,Math.min(PI,start+.9))
 }
 for(let i=0;i<7;i++){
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
   for(const [width,alpha,col] of [[13,.16,b],[6,.48,a],[2.2,1,light?v:'#ffffff']])line(points,col,width*(branch?.48:1),energy*alpha)
  }
  for(const theta of [-1.12,2.06,.27,3.52]){
   const R=66+reach*(abs(cos(theta))>.8?169:91)
   bolt(66*cos(theta),66*sin(theta),R*cos(theta+.12),R*sin(theta+.12),false)
  }
 }
 c.restore()
}
