// MOD-406: WeChat chunk transport with incremental UTF-8 byte buffering.
import { apiUrl, getToken } from './http'

export function receiveResponse(id,onEvent,signal,after=0) {
  let current,cursor=after,disconnected=false
  const promise=(async()=>{
    for(let retry=0;retry<3;retry++) {
      current=receiveOnce(id,event=>{onEvent(event);if(Number.isInteger(event.seq))cursor=event.seq},signal,cursor)
      try{return await current.promise}catch(error){if(disconnected||error.code||cursor<=after||retry===2||!['连接中断，回应未完成','回应顺序异常'].includes(error.message))throw error}
    }
  })()
  return {promise,abort:()=>{disconnected=true;current?.abort()}}
}

function receiveOnce(id, onEvent, signal, after = 0) {
  let bytes = [], pending = '', done = false, seq = after, task
  const promise = new Promise((resolve, reject) => {
    task = uni.request({ url: apiUrl(`/cyber/inquiries/${id}/response?after=${after}`), method: 'GET', enableChunked: true, responseType: 'arraybuffer', timeout: 95000,
      header: { Authorization: `Bearer ${getToken()}` },
      success: response => response.statusCode === 200 && done ? resolve() : reject(new Error('连接中断，回应未完成')),
      fail: () => reject(new Error('连接中断，回应未完成')) })
    if (!task.onChunkReceived) { task.abort(); reject(new Error('当前平台不支持增量回应')); return }
    task.onChunkReceived(part => {
      try {
        bytes.push(...new Uint8Array(part.data))
        let end = bytes.length
        let start = end - 1
        while (start >= 0 && (bytes[start] & 0xc0) === 0x80) start--
        if (start >= 0) {
          const lead = bytes[start], needed = lead < 128 ? 1 : lead < 224 ? 2 : lead < 240 ? 3 : 4
          if (end - start < needed) end = start
        }
        pending += decodeURIComponent(bytes.slice(0, end).map(value => '%' + value.toString(16).padStart(2, '0')).join(''))
        bytes = bytes.slice(end)
        if (pending.length > 32768) throw new Error('回应帧过大')
        let boundary
        while ((boundary = pending.indexOf('\n\n')) >= 0) {
          const frame = pending.slice(0, boundary); pending = pending.slice(boundary + 2)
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
      } catch (error) { reject(error); task.abort() }
    })
  })
  return { promise, abort: () => task?.abort() }
}
