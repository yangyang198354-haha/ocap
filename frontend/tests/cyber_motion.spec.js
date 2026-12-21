import { afterEach, expect, it, vi } from 'vitest'
import { createCyberMotion, cyberPixelRatio } from '../../shared/cyberMotion.mjs'

afterEach(() => vi.restoreAllMocks())

it('matches the demo sampling ratio on desktop and high-density screens', () => {
  expect(cyberPixelRatio(1)).toBe(1.35)
  expect(cyberPixelRatio(3)).toBe(2.5)
})

it.each(['neon', 'bento', 'terminal'])('%s keeps a short answer alive through charge and discharge', theme => {
  let now = 0, pending, strokes, stars
  vi.spyOn(Date, 'now').mockImplementation(() => now)
  const ctx = new Proxy({
    clearRect() { strokes = stars = 0 },
    lineTo() { strokes++ },
    arc(x, y, r) { if (r < 1.2) stars++ },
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
  const welcome = createCyberMotion(canvas, false)
  welcome.update(theme, 'idle', false)
  expect(stars).toBe(650)
  expect(pending).toBeUndefined()
  const avatar = createCyberMotion(canvas, true)
  avatar.update(theme, 'thinking', true)
  const quiet = strokes
  avatar.update(theme, 'speaking', true)
  advance(10)
  avatar.update(theme, 'idle', true)
  advance(25)
  const absorbing = strokes
  expect(absorbing).toBeGreaterThan(quiet)
  advance(20)
  expect(strokes).toBeGreaterThan(absorbing)
  advance(40)
  expect(strokes).toBe(quiet)
  avatar.stop()
  expect(pending).toBeNull()
})
