import { afterEach, expect, it, vi } from 'vitest'
import { createCyberMotion, cyberPixelRatio } from '../../shared/cyberMotion.mjs'

afterEach(() => vi.restoreAllMocks())

it('matches the demo sampling ratio on desktop and high-density screens', () => {
  expect(cyberPixelRatio(1)).toBe(1.35)
  expect(cyberPixelRatio(3)).toBe(2.5)
})

it('accelerates with successive taps, discharges at maximum charge and returns to idle', () => {
  let now = 0, pending, strokes, curved, dashed, diskOffset
  vi.spyOn(Date, 'now').mockImplementation(() => now)
  const ctx = new Proxy({
    clearRect() { strokes = 0; diskOffset = null },
    beginPath() { curved = false }, quadraticCurveTo() { curved = true },
    setLineDash(pattern) { dashed = pattern.length > 0 },
    save() { this.stack.push(dashed) }, restore() { dashed = this.stack.pop() }, stack: [],
    lineTo() { strokes++ },
    stroke() { if (curved && dashed && diskOffset === null) diskOffset = Math.abs(this.lineDashOffset) },
    createLinearGradient: () => ({ addColorStop() {} }),
    createRadialGradient: () => ({ addColorStop() {} })
  }, { get: (target, key) => target[key] ?? (() => {}) })
  const motion = createCyberMotion({width:850,height:440,getContext:()=>ctx,
    requestAnimationFrame(fn) { pending=fn; return 1 }, cancelAnimationFrame() { pending=null }},false,{mobile:true})
  const advance = n => { for(let i=0;i<n;i++) { now+=34; pending() } }
  motion.update('bento','idle',true)
  advance(10)
  const quiet = strokes, baseline = diskOffset
  motion.charge(); advance(10)
  const charged = diskOffset
  expect(charged - baseline).toBeGreaterThan(baseline)
  expect(strokes).toBe(quiet)
  motion.charge(); motion.charge(); advance(5)
  expect(strokes).toBe(quiet)
  motion.charge(); advance(10)
  expect(strokes).toBeGreaterThan(quiet)
  advance(120)
  expect(strokes).toBe(quiet)
  const cooled = diskOffset; advance(10)
  expect(diskOffset - cooled).toBeLessThan(charged - baseline)
  motion.stop()
  expect(pending).toBeNull()
})

it.each([false, true].flatMap(small => [false, true].map(mobile => ({ small, mobile }))))(
  'moves the two sides of the Aurora disk in opposite directions (avatar=$small, mobile=$mobile)', ({ small, mobile }) => {
  let now = 0, pending, curved, dashed
  const offsets = []
  vi.spyOn(Date, 'now').mockImplementation(() => now)
  const ctx = new Proxy({
    clearRect() { offsets.length = 0 },
    beginPath() { curved = false },
    quadraticCurveTo() { curved = true },
    setLineDash(pattern) { dashed = pattern.length > 0 },
    save() { this.stack.push(dashed) },
    restore() { dashed = this.stack.pop() },
    stack: [],
    stroke() { if (curved && dashed) offsets.push(this.lineDashOffset) },
    createLinearGradient: () => ({ addColorStop() {} }),
    createRadialGradient: () => ({ addColorStop() {} })
  }, { get: (target, key) => target[key] ?? (() => {}) })
  const motion = createCyberMotion({
    width: small ? 224 : 480, height: small ? 148 : 240, getContext: () => ctx,
    requestAnimationFrame(fn) { pending = fn; return 1 },
    cancelAnimationFrame() { pending = null }
  }, small, { web: !mobile, mobile })
  motion.update('bento', 'idle', true)
  const initial = [...offsets]
  now += 80
  pending()
  expect(offsets).toHaveLength(2)
  expect(offsets[0]).toBeLessThan(initial[0])
  expect(offsets[1]).toBeGreaterThan(initial[1])
  motion.update('bento', 'idle', false)
  expect(pending).toBeNull()
})

it.each(['neon', 'bento', 'terminal'].flatMap(theme => ['legacy', 'web', 'mobile'].map(platform => ({ theme, platform }))))(
  '$theme ($platform) keeps a short answer alive through charge and discharge', ({ theme, platform }) => {
  const web = platform === 'web', mobile = platform === 'mobile'
  const enhanced = web || mobile
  let now = 0, pending, strokes, stars, segments, trails, orbits
  vi.spyOn(Date, 'now').mockImplementation(() => now)
  const ctx = new Proxy({
    clearRect() { strokes = stars = trails = orbits = 0 },
    beginPath() { segments = 0 },
    lineTo() { strokes++; segments++ },
    stroke() { if (segments > 1) trails++ },
    arc(x, y, r) { if (r < 1.2) stars++ },
    ellipse(x, y, rx, ry, rotation, start, end) { if (end - start >= 2 * Math.PI) orbits++ },
    createLinearGradient: () => ({ addColorStop() {} }),
    createRadialGradient: () => ({ addColorStop() {} })
  }, { get: (target, key) => target[key] ?? (() => {}) })
  const canvas = {
    width: 690, height: 360, getContext: () => ctx,
    requestAnimationFrame(fn) { pending = fn; return 1 },
    cancelAnimationFrame() { pending = null }
  }
  const advance = n => {
    for (let i = 0; i < n; i++) { now += 20; pending() }
  }
  const welcome = createCyberMotion(canvas, false, { web, mobile })
  welcome.update(theme, 'idle', false)
  expect(stars).toBe(mobile ? 360 : 650)
  expect(pending).toBeUndefined()
  expect(trails > 0).toBe(enhanced)
  const avatar = createCyberMotion(canvas, true, { web, mobile })
  if (web) {
    avatar.update(theme, 'idle', false)
    const avatarTrails = trails
    const avatarOrbits = orbits
    const sidebar = createCyberMotion(canvas, true, { web, sidebar: true })
    sidebar.update(theme, 'idle', false)
    expect(orbits).toBeGreaterThan(avatarOrbits)
    expect(trails).toBeGreaterThan(avatarTrails)
    expect(pending).toBeUndefined()
  }
  avatar.update(theme, 'thinking', true)
  const quiet = strokes
  avatar.update(theme, 'speaking', true)
  advance(10)
  avatar.update(theme, 'idle', true)
  advance(25)
  const absorbing = strokes
  if (enhanced) expect(absorbing).toBe(quiet)
  else expect(absorbing).toBeGreaterThan(quiet)
  advance(20)
  expect(strokes).toBeGreaterThan(absorbing)
  advance(40)
  expect(strokes).toBe(quiet)
  avatar.stop()
  expect(pending).toBeNull()
})
