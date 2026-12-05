import { afterEach, describe, expect, it, vi } from 'vitest'
import { streamAnswer } from '../utils/cyberStream'
const frame = (seq, type, data = {}) => `data: ${JSON.stringify({ seq, type, data })}\n\n`
afterEach(() => vi.unstubAllGlobals())
describe('UNIT AC-433-01/02', () => {
  it('TC-UNIT-010 decodes Chinese across every byte boundary and multiple frames', async () => {
    let chunk, response
    const abort = vi.fn()
    vi.stubGlobal('uni', { getStorageSync: () => '', request: vi.fn(options => { response = options; return { abort, onChunkReceived: fn => { chunk = fn } } }) })
    const events = [], stream = streamAnswer('id', e => events.push(e))
    const bytes = new TextEncoder().encode(frame(1, 'delta', { text: '中文案件' }) + frame(2, 'done'))
    for (const value of bytes) chunk({ data: new Uint8Array([value]).buffer })
    response.success({ statusCode: 200 })
    await stream.promise
    expect(events[0].data.text).toBe('中文案件')
    expect(events.map(e => e.type)).toEqual(['delta', 'done'])
    stream.abort(); expect(abort).toHaveBeenCalled()
  })
  it('TC-UNIT-011 rejects no-done response and explicit error', async () => {
    let response, chunk
    const abort = vi.fn()
    vi.stubGlobal('uni', { getStorageSync: () => '', request: options => { response = options; return { abort, onChunkReceived: fn => { chunk = fn } } } })
    const first = streamAnswer('id', () => {})
    response.success({ statusCode: 200 })
    await expect(first.promise).rejects.toThrow('未完成')
    const second = streamAnswer('id', () => {})
    chunk({ data: new TextEncoder().encode(frame(1, 'error', { message: '不可用' })).buffer })
    await expect(second.promise).rejects.toThrow('不可用')
    expect(abort).toHaveBeenCalled()
  })
})
