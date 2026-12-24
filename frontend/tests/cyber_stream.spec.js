import { afterEach, describe, expect, it, vi } from 'vitest'
import { eventDecoder, receiveResponse } from '../src/shared/cyberStream'
import { toWav } from '../src/shared/cyberAudio'

const frame = (seq, type, data = {}) => `data: ${JSON.stringify({ seq, type, data })}\n\n`
afterEach(() => vi.unstubAllGlobals())
describe('UNIT AC-432-01/02 AC-435-01/02', () => {
  it('receives live draft and archived events in a single sequence', () => {
    const events = [], parser = eventDecoder(event => events.push(event))
    const wire = frame(1, 'thinking') + ': live\n\n' + frame(2, 'draft', { text: '首段' }) +
      frame(3, 'delta', { text: '回答' }) + frame(4, 'done')
    for (const char of wire) parser.push(char)
    parser.finish()
    expect(events.map(event => event.seq)).toEqual([1, 2, 3, 4])
    expect(events[1].data.text).toBe('首段')
  })
  it('reads allowlisted task progress comments without changing the answer cursor', () => {
    const events = [], parser = eventDecoder(event => events.push(event))
    parser.push(': progress RUN')
    parser.push('NING\n\n: progress PRIVATE\n\n' + frame(1, 'delta', { text: '回答' }) + frame(2, 'done'))
    parser.finish()
    expect(events.map(event => event.type)).toEqual(['progress', 'delta', 'done'])
    expect(events[0].data.stage).toBe('RUNNING')
  })
  it('TC-UNIT-007 decodes split UTF8 bytes and frames through real fetch reader', async () => {
    const bytes = new TextEncoder().encode(frame(1, 'delta', { text: '案件尚未判决' }) + frame(2, 'done'))
    let cursor = 0
    const reader = { read: vi.fn(async () => cursor < bytes.length ? { value: bytes.slice(cursor, ++cursor), done: false } : { done: true }), cancel: vi.fn(), releaseLock: vi.fn() }
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, body: { getReader: () => reader } })))
    const events = []
    await receiveResponse('id', e => events.push(e), new AbortController().signal)
    expect(events.map(e => e.type)).toEqual(['delta', 'done'])
    expect(events[0].data.text).toBe('案件尚未判决')
    expect(reader.cancel).toHaveBeenCalled()
  })
  it('TC-UNIT-008 rejects interruption, error and reordered frames', () => {
    const parser = eventDecoder(() => {})
    parser.push(frame(1, 'delta'))
    expect(() => parser.finish()).toThrow('未完成')
    expect(() => parser.push(frame(1, 'done'))).not.toThrow()
    expect(() => parser.finish()).toThrow('未完成') // duplicate cannot terminate a different event
    expect(() => eventDecoder(() => {}).push(frame(1, 'error', { message: '拒绝' }))).toThrow('拒绝')
  })
  it('TC-UNIT-009 encodes mono PCM WAV with correct clipping and header', async () => {
    const close = vi.fn()
    vi.stubGlobal('AudioContext', class { decodeAudioData() { return Promise.resolve({ length: 3, duration: 1, sampleRate: 8000, numberOfChannels: 1, getChannelData: () => [-2, 0, 2] }) } close = close })
    const blob = await toWav({ arrayBuffer: async () => new ArrayBuffer(1) })
    const buffer = await new Promise(resolve => { const reader = new FileReader(); reader.onload = () => resolve(reader.result); reader.readAsArrayBuffer(blob) })
    const view = new DataView(buffer)
    expect(String.fromCharCode(...new Uint8Array(buffer).slice(0, 4))).toBe('RIFF')
    expect(view.getUint32(24, true)).toBe(8000)
    expect(view.getUint16(22, true)).toBe(1)
    expect([44, 46, 48].map(i => view.getInt16(i, true))).toEqual([-32768, 0, 32767])
    expect(close).toHaveBeenCalled()
  })
})
