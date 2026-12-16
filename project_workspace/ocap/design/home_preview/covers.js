// 首页样稿封面，全部使用本地矢量图，详情沿用列表的封面。
const covers = {
  garage: `
  <defs>
    <linearGradient id="floor" x2="0" y2="1"><stop stop-color="#ffe2a1"/><stop offset="1" stop-color="#ad665a"/></linearGradient>
    <linearGradient id="roof" x2="0" y2="1"><stop stop-color="#351e37"/><stop offset="1" stop-color="#ff9963"/></linearGradient>
    <g id="car">
      <path d="M0 26V9L6 0H32L39 10V26Z" fill="#25213b"/>
      <path d="M4 10 8 2H30L35 10" fill="#935969"/>
      <path d="M2 14h10m15 0h10" stroke="#ffd99d" stroke-width="3"/>
      <path d="M2 26h6m22 0h6" stroke="#140f20" stroke-width="6"/>
    </g>
  </defs>
  <path fill="url(#roof)" d="M0 0H320V200H0Z"/>
  <path fill="url(#floor)" d="M0 128H320V200H0Z"/>
  <path stroke="#ffe8b7" fill="none" stroke-width="3" d="M-50 206 148 126M371 206 177 126M0 170H65M256 170H320M0 184H36M286 184H320"/>
  <path fill="#ed6338" d="m160 147-21 17h13l-3 19h23l-4-19h15Z"/>
  <path d="M10 0 152 116M310 0 168 116M50 0 155 116M270 0 165 116" stroke="#963e3c" stroke-width="6"/>
  <path d="M0 12H320M0 52H320M0 80H320M0 98H320M0 110H320" stroke="#412337" stroke-width="10"/>
  <path d="M100 24H220M119 62H201M136 88H184M145 104H175" stroke="#ffe490" stroke-width="8"/>
  <path d="M100 24H220M119 62H201M136 88H184M145 104H175" stroke="#fffcea" stroke-width="4"/>
  <path d="M0 67H320V73H0ZM0 92H320V96H0Z" fill="#e25537"/>
  <path d="M0 108H130V137H0ZM190 108H320V137H190Z" fill="#642e3d"/>
  <use href="#car" transform="translate(97 113) scale(.8)"/><use href="#car" transform="translate(188 113) scale(.8)"/>
  <use href="#car" transform="translate(47 109) scale(1.34)"/><use href="#car" transform="translate(224 109) scale(1.34)"/>
  <use href="#car" transform="translate(-36 108) scale(2.1)"/><use href="#car" transform="translate(278 108) scale(2.1)"/>
  <path stroke="#ffae4f" stroke-width="15" d="M52 48V163M271 48V163M99 81V143M221 81V143"/>
  <path stroke="#fff0ba" stroke-width="15" d="M52 48V106M271 48V106M99 81V113M221 81V113"/>
  <path stroke="#482137" stroke-width="7" d="M42 48V163M281 48V163M90 81V143M230 81V143"/>
  <path stroke="#492831" stroke-width="6" d="m44 130 16-8m-16 21 16-8m203-5 16-8m-16 21 16-8"/>
  `,
  garden: `
  <defs>
    <linearGradient id="sky" x2="0" y2="1"><stop stop-color="#5ab5df"/><stop offset=".58" stop-color="#fff5c8"/><stop offset="1" stop-color="#a8cf52"/></linearGradient>
    <g id="tree"><path d="M0 0V94M0 61 -28 30M0 40 14 22" stroke="#534431" stroke-width="6"/>
    <path d="M-43 43Q-64 18-40 8Q-45-14-23-14Q-2-45 21-18Q54-17 42 13Q67 54 20 53L3 41Z" fill="#21735a"/>
    <circle cx="-24" cy="12" r="26" fill="#60a648"/><circle cx="7" cy="-2" r="28" fill="#7cbc42"/><circle cx="19" cy="14" r="15" fill="#bcdb41"/><circle cx="-9" cy="-15" r="16" fill="#c6e565"/></g>
  </defs>
  <path fill="url(#sky)" d="M0 0H320V200H0Z"/>
  <circle cx="180" cy="52" r="24" fill="#fffce1"/>
  <path fill="#9bb6af" d="M65 131V46H91V27H124V128M204 131V67H237V30H269V131"/>
  <path stroke="#deefe5" stroke-width="32" stroke-dasharray="3 7" d="M107 33V121M249 33V121"/>
  <path fill="#87b538" d="M0 113Q150 128 320 107V200H0Z"/>
  <path fill="#f3deb1" d="M161 117Q230 133 155 148T198 200H70Q43 165 132 144T161 117"/>
  <use href="#tree" transform="translate(132 85) scale(.43)"/><use href="#tree" transform="translate(206 64) scale(.75)"/>
  <use href="#tree" transform="translate(81 48) scale(1.1)"/><use href="#tree" transform="translate(269 36) scale(1.33)"/>
  <use href="#tree" transform="translate(19 19) scale(1.68)"/>
  <path fill="#14644c" d="M0 149Q12 120 33 141Q49 119 74 134Q101 135 65 155L20 200H0ZM320 200H240Q178 155 235 151Q256 130 272 143Q298 119 320 145Z"/>
  <path stroke="#ffe888" stroke-width="9" stroke-dasharray="6 12" fill="none" d="M0 159 56 142M233 164 320 139M276 170 320 156"/>
  `,
  finance: `
  <defs>
    <linearGradient id="sky" x2=".8" y2="1"><stop stop-color="#151b58"/><stop offset="1" stop-color="#216adc"/></linearGradient>
    <linearGradient id="bar" x2="0" y2="1"><stop stop-color="#61edff"/><stop offset="1" stop-color="#475dfb"/></linearGradient>
    <pattern id="grid" width="22" height="22" patternUnits="userSpaceOnUse"><path d="M22 0H0V22" fill="none" stroke="#54b5ff" opacity=".45"/></pattern>
  </defs>
  <path fill="url(#sky)" d="M0 0H320V200H0Z"/><path fill="url(#grid)" d="M0 0H320V200H0Z"/>
  <path d="m0 142 47-42 36 7 52-55 22 17 46-37 33 29 91-50" stroke="#a5ceff" stroke-width="4" fill="none"/>
  <path fill="url(#bar)" d="M28 178V147H54V178ZM72 178V133H98V178ZM116 178V98H142V178ZM160 178V116H186V178ZM204 178V78H230V178ZM248 178V50H274V178Z"/>
  <circle cx="232" cy="130" r="52" fill="#ffb143" stroke="#ffdb87" stroke-width="6"/>
  <circle cx="232" cy="130" r="44" stroke="#f49735" stroke-width="3" fill="none"/>
  <path d="m212 104 20 24 20-24m-20 24v30m-20-30h40m-40 13h40" stroke="#fff9cd" stroke-width="8" fill="none"/>
  `,
  avatar: `
  <rect width="200" height="200" fill="#ffd7a3"/>
  <path fill="#df612d" d="M23 119 24 22 81 63H119L176 22 177 119 100 177Z"/>
  <path fill="#fa8a3c" d="M14 126 57 59 100 51 142 59 186 126 100 180Z"/>
  <path fill="#fff5d5" d="M14 126Q54 96 100 139Q146 96 186 126L100 180Z"/>
  <path d="M52 110q9-18 20 0m56 0q11-18 20 0" fill="none" stroke="#422734" stroke-width="7" stroke-linecap="round"/>
  <path d="M85 137H115L100 150Z" fill="#422734"/>
  `
}
function cover(canvas,key){
  const vector=covers[key]
  if(!vector)return landscape(canvas,key)
  const picture=new Image()
  picture.onload=()=>canvas.getContext('2d',{willReadFrequently:true}).drawImage(picture,0,0,canvas.width,canvas.height)
  picture.src='data:image/svg+xml;charset=utf-8,'+encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="'+(key==='avatar'?200:320)+'" height="200">'+vector+'</svg>')
}
