// MOD-406: incremental UTF-8 SSE decoding; done is the only completion signal.
import { apiUrl, getToken } from './http'

export function eventDecoder(onEvent, after = 0) {
  let pending = '', seq = after, done = false
  return {
    push(text) {
      pending += text.replace(/\r\n/g, '\n')
      if (pending.length > 32768) throw new Error('回应帧过大')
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
        if (!Number.isInteger(event.seq)) throw new Error('回应顺序异常')
        if (event.seq <= seq) continue
        if (event.seq !== seq + 1) throw new Error('回应顺序异常')
        seq = event.seq
        if (event.type === 'error') { onEvent(event); const error = new Error(event.data.message || '回应失败'); error.code = event.data.code; throw error }
        onEvent(event)
        if (event.type === 'done') done = true
      }
    },
    finish() { if (!done) throw new Error('连接已中断，回应未完成') }
  }
}

export async function receiveResponse(id,onEvent,signal,after=0) {
  let cursor=after
  for(let retry=0;retry<3;retry++) {
    try {return await receiveOnce(id,event=>{onEvent(event);if(Number.isInteger(event.seq))cursor=event.seq},signal,cursor)}
    catch(error) {if(signal?.aborted||error.code||retry===2||!['连接已中断，回应未完成','回应顺序异常'].includes(error.message))throw error}
  }
}

async function receiveOnce(id, onEvent, signal, after = 0) {
  const response = await fetch(apiUrl(`/cyber/inquiries/${id}/response?after=${after}`), { headers: { Authorization: `Bearer ${getToken()}` }, signal })
  if (!response.ok || !response.body) throw new Error('无法接收回应')
  const reader = response.body.getReader(), decoder = new TextDecoder(), parser = eventDecoder(onEvent, after)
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
