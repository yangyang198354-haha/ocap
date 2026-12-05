// MOD-406: encode browser recordings as mono PCM WAV for server duration validation.
export async function toWav(blob) {
  const context = new AudioContext()
  try {
    const audio = await context.decodeAudioData(await blob.arrayBuffer())
    if (!audio.length || audio.duration > 60) throw new Error('录音须在60秒内')
    const buffer = new ArrayBuffer(44 + audio.length * 2), view = new DataView(buffer)
    const word = (offset, value) => [...value].forEach((char, index) => view.setUint8(offset + index, char.charCodeAt(0)))
    word(0, 'RIFF'); view.setUint32(4, 36 + audio.length * 2, true); word(8, 'WAVE'); word(12, 'fmt ')
    view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true)
    view.setUint32(24, audio.sampleRate, true); view.setUint32(28, audio.sampleRate * 2, true)
    view.setUint16(32, 2, true); view.setUint16(34, 16, true); word(36, 'data'); view.setUint32(40, audio.length * 2, true)
    const channels = Array.from({ length: audio.numberOfChannels }, (_, index) => audio.getChannelData(index))
    for (let index = 0; index < audio.length; index++) {
      const sample = Math.max(-1, Math.min(1, channels.reduce((sum, channel) => sum + channel[index], 0) / channels.length))
      view.setInt16(44 + index * 2, sample < 0 ? sample * 32768 : sample * 32767, true)
    }
    return new Blob([buffer], { type: 'audio/wav' })
  } finally { await context.close() }
}
