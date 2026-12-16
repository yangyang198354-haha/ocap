// 以同一组地标绘制三幅社区天际线。固定随机种子，让建筑与窗灯在换肤时保持位置。
function landscape(canvas, mode) {
  const themes = {
    neon: ['#17154b','#503996','#ef739e','#ffbf99','#fff1d2','#ac5eaa','#563885','#2d2864','#181846','#0d1234','#62faff','#ff6dac','#372367','#ff607f'],
    bento: ['#88b8ff','#b2d8ff','#ffcbbc','#ffedd3','#fffdf0','#d3b8cf','#abadd6','#728bc3','#556fac','#374880','#fffad4','#ffcbab','#94bbeb','#e44a62'],
    terminal: ['#070f0b','#173124','#637d35','#d4f975','#edff91','#657838','#455e35','#2d482c','#192d20','#08150f','#d5ff63','#f8c353','#273b1c','#c9fc56'],
  }
  const p = themes[mode], term=mode==='terminal', day=mode==='bento'
  const c=canvas.getContext('2d',{willReadFrequently:true})
  const mini=canvas.id!=='city'
  const W=1200,H=280
  c.setTransform(canvas.width/W,0,0,canvas.height/H,0,0)
  if(mini) c.setTransform(canvas.height/H,0,0,canvas.height/H,-canvas.height/H*670,0)
  let seed=381
  const rnd=()=> (seed=seed*16807%2147483647)/2147483647
  function rect(x,y,w,h,color,alpha=1){
    c.globalAlpha=alpha;c.fillStyle=color;c.fillRect(x,y,w,h);c.globalAlpha=1
  }
  function disk(x,y,r,color,alpha=1){
    c.globalAlpha=alpha;c.fillStyle=color;c.beginPath();c.arc(x,y,r,0,Math.PI*2);c.fill();c.globalAlpha=1
  }
  function line(a,b,x,y,color,width=1,alpha=1){
    c.strokeStyle=color;c.lineWidth=width;c.globalAlpha=alpha;c.beginPath();c.moveTo(a,b);c.lineTo(x,y);c.stroke();c.globalAlpha=1
  }
  function poly(points,color){
    c.fillStyle=color;c.beginPath()
    for(const [x,y] of points)c.lineTo(x,y)
    c.closePath();c.fill()
  }
  function gradient(y,end,colors){
    const g=c.createLinearGradient(0,y,0,end)
    colors.forEach((v,i)=>g.addColorStop(i/(colors.length-1),v))
    return g
  }
  function glow(x,y,r,color,alpha){
    const g=c.createRadialGradient(x,y,0,x,y,r);g.addColorStop(0,color);g.addColorStop(1,color+'00')
    disk(x,y,r,g,alpha)
  }
  rect(0,0,W,H,gradient(0,172,p.slice(0,4)))
  const sx=808,sy=115
  glow(sx,sy,235,p[3],.8)
  for(let n=0;n<235;n++){
    const x=rnd()*W,y=rnd()*126
    disk(x,y,.25+rnd()*.8,p[4],rnd()*.85)
    if(n%31===0){line(x-3,y,x+3,y,p[4],.5);line(x,y-3,x,y+3,p[4],.5)}
  }
  if(!term){
    for(let i=0;i<5;i++){
      const x=450+rnd()*620,y=rnd()*69
      const g=c.createLinearGradient(x,y,x+80,y-36);g.addColorStop(0,p[4]);g.addColorStop(1,p[4]+'00')
      line(x,y,x+80,y-36,g,1.3,.85)
    }
  }
  disk(sx,sy,47,gradient(67,164,[p[4],p[3]]))
  if(term||mode==='neon')for(let j=0;j<9;j++)rect(sx-47,sy+j*5,94,1+j*.35,p[2],.64)
  for(let n=0;n<44;n++){
    const x=rnd()*W,y=52+rnd()*99,w=rnd()*84+9
    for(let j=0;j<13;j++)rect(x+rnd()*w*.65,y+rnd()*5,w*rnd(),rnd()*1.5,p[4],.16)
  }
  for(let l=0;l<3;l++){
    const pts=[[0,H]]
    let jag=0
    for(let x=0;x<=W;x+=3){
      jag=jag*.92+(rnd()-.5)*4
      pts.push([x,142+22*l+Math.sin(x*.021+l*5)*11+Math.sin(x*.06+l)*3+jag-Math.abs(x-795)*.073])
    }
    pts.push([W,H]);poly(pts,p[5+l])
  }
  function block(x,y,w,b,k){
    const color=p[k],light=x<sx?x+w:x,dx=x<sx?-1:1
    rect(x,y,w,b-y,color)
    rect(light,y,w*.29*dx,b-y,p[k-1],.62)
    const neon=rnd()>.48?p[10]:p[11]
    if(rnd()<.6){
      rect(x+w*.12,y-4,w*.66,4,color)
      rect(x+w*.65,y-10,1,7,color)
      disk(x+w*.65,y-10,.8,neon)
    }
    if(w>12){
      line(x,y,x+w,y,neon,.9,.85)
      if(rnd()>.52)line(light,y,light,b,neon,1,.8)
      if(rnd()>.6)rect(x+w*.15,y+2,1.5,(b-y)*.77,neon,.75)
    }
    const wide=rnd()>.68
    for(let j=y+4;j<b-1;j+=wide?3.5:5){
      for(let m=x+2;m<x+w-2;m+=wide?8:4){
        const lit=rnd()
        rect(m,j,wide?6:1.9,wide?1:1.7,lit>.73?neon:p[k-2],.27+rnd()*.66)
      }
    }
  }
  for(let l=0;l<3;l++){
    for(let x=0;x<W;){
      const w=4+rnd()*(11+l*7)
      const h=7+rnd()*(29+l*8)+Math.min(80,Math.abs(x-800)*.27)*rnd()
      block(x,190+l*12-h,w,224,6+l);x+=w+1+rnd()*4
    }
  }
  // 电视塔、塔冠灯带和临水楼群
  const tx=923
  for(const s of [-1,1]){
    poly([[tx+3*s,82],[tx+s*5,82],[tx+s*13,211],[tx+s*6,211]],p[9])
    line(tx+4*s,100,tx+s*12,207,p[10],1.2)
  }
  rect(tx-1,15,2,70,p[9]);rect(tx-2,41,4,36,p[8]);rect(tx-4,56,8,31,p[9])
  for(const [y,w] of [[47,5],[67,8],[74,17],[79,20],[85,16],[91,10],[101,7]]){
    rect(tx-w,y,w*2,5,p[9]);rect(tx-w,y,w*2,1.8,p[11])
    for(let i=tx-w+1;i<tx+w;i+=3)rect(i,y+2,1,2,p[10])
  }
  glow(tx,16,10,p[11],.8);disk(tx,15,1.7,p[4])
  for(const [x,y,w] of [[570,92,29],[627,107,21],[655,69,28],[684,133,18],[853,127,17],[876,117,22],[955,97,30],[981,72,35],[1010,103,23],[1046,53,43],[1098,87,38],[1138,34,40]]){
    block(x,y,w,217,8)
    for(let u=0;u<3;u++)rect(x+w-4-u*3,y+1,1,48,p[10],.61)
  }
  for(let x=0;x<1200;x+=14+rnd()*13){
    const y=212-16*rnd()-Math.abs(x-800)*rnd()*.18
    block(x,y,13+rnd()*20,225,9)
  }
  rect(0,221,W,59,gradient(221,280,[p[8],p[12],p[9]]))
  for(let n=0;n<2300;n++){
    const x=rnd()*W,y=rnd()*59
    const light=Math.abs(x-sx)<(rnd()*80+y*.5)
    rect(x,221+y,1+rnd()*12,.4+rnd(),light?p[3]:rnd()>.64?p[10]:p[11],rnd()*(light?.9:.42))
  }
  for(let x=0;x<W;x+=5){
    const col=rnd()>.55?p[11]:p[10]
    glow(x,219,6,col,.43);rect(x,218,3,1.7,col)
    if(rnd()<.15)for(let y=223;y<250+rnd()*25;y+=2)rect(x+rnd()*5,y,rnd()*6,1,col,rnd()*.6)
  }
  for(const [x,y] of [[751,64],[770,53],[781,64],[734,78],[795,45],[715,56]]){
    line(x-5,y-2,x,y+1,p[8],1.4);line(x,y+1,x+4,y-3,p[8],1.4)
  }
  // 近景树影和散落的枫叶
  function leaf(x,y,s,a,color){
    c.save();c.translate(x,y);c.rotate(a);c.scale(s,s)
    poly([[0,6],[-8,7],[-6,4],[-14,-2],[-10,-2],[-11,-7],[-4,-3],[-5,-12],[-2,-10],[0,-17],[3,-9],[6,-12],[4,-2],[11,-8],[10,-3],[15,-4],[7,4],[9,7],[1,6],[1,12],[0,12]],color);c.restore()
  }
  function branch(x,y,angle,len,d){
    const a=x+Math.cos(angle)*len,b=y+Math.sin(angle)*len
    line(x,y,a,b,p[9],d*1.65)
    if(d>1)for(let i=-1;i<2;i++)branch(a,b,angle+i*.57+rnd()*.27-.13,len*(.51+rnd()*.25),d-1)
    else for(let j=0;j<10;j++)leaf(a+rnd()*52-26,b+rnd()*34-17,.17+rnd()*.41,rnd()*6,[p[9],p[8],p[13],p[11]][Math.floor(rnd()*3.4)])
  }
  branch(1210,3,3.04,99,5);branch(1207,0,2.1,70,4)
  branch(1210,278,3.46,85,4)
  for(const [x,y,s] of [[594,68,.66],[535,128,1],[728,27,.32],[1068,154,.55],[974,47,.66],[555,39,.32],[749,247,.58],[1110,184,1.12]])leaf(x,y,s,x,p[13])
  if(term){
    for(let y=0;y<H;y+=3)rect(0,y,W,1,'#000000',.24)
    for(let x=0;x<W;x+=32)rect(x,0,.5,H,p[10],.1)
    for(let y=0;y<H;y+=32)rect(0,y,W,.5,p[10],.1)
  }
}
