// MOD-406: incremental UTF-8 SSE decoding; done is the only completion signal.
import { apiUrl, getToken } from './http'

export function eventDecoder(onEvent) {
  let pending = '', seq = 0, done = false
  return {
    push(text) {
      pending += text.replace(/\r\n/g, '\n')
      if (pending.length > 32768) throw new Error('回答帧过大')
      let boundary
      while ((boundary = pending.indexOf('\n\n')) >= 0) {
        const frame = pending.slice(0, boundary)
        pending = pending.slice(boundary + 2)
        if (frame === ': progress QUEUED' || frame === ': progress RUNNING') {
          onEvent({ type: 'progress', data: { stage: frame.slice(11) } })
          continue
        }
        if (!frame.startsWith('data: ')) continue
        const event = JSON.parse(frame.slice(6))
        if (!Number.isInteger(event.seq) || event.seq <= seq) throw new Error('回答顺序异常')
        seq = event.seq
        if (event.type === 'error') throw new Error(event.data.message || '回答失败')
        onEvent(event)
        if (event.type === 'done') done = true
      }
    },
    finish() { if (!done) throw new Error('连接已中断，回答未完成') }
  }
}

export async function streamAnswer(id, onEvent, signal) {
  const response = await fetch(apiUrl(`/cyber/questions/${id}/stream`), { headers: { Authorization: `Bearer ${getToken()}` }, signal })
  if (!response.ok || !response.body) throw new Error('无法接收回答')
  const reader = response.body.getReader(), decoder = new TextDecoder(), parser = eventDecoder(onEvent)
  try {
    while (true) {
      const part = await reader.read()
      if (part.done) break
      parser.push(decoder.decode(part.value, { stream: true }))
    }
    parser.push(decoder.decode())
    parser.finish()
  } finally { await reader.cancel(); reader.releaseLock() }
}
