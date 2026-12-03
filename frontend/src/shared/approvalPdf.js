// MOD-SIG-05 / IFC-SIG-09：认证Blob下载，令牌不放进新窗口地址。
import { approvalApi } from './api'

export async function downloadApprovalPdf(id, options = {}) {
  const popup = options.print ? window.open('', '_blank') : null
  try {
    const blob = await approvalApi.pdf(id, options)
    if (!(blob instanceof Blob) || !blob.size || !blob.type.includes('application/pdf')) {
      let message = 'PDF下载失败，请重试'
      if (blob?.text) { try { message = JSON.parse(await blob.text()).message || message } catch { /* 错误页不是PDF */ } }
      throw new Error(message)
    }
    const url = URL.createObjectURL(blob)
    if (options.print && popup) {
      popup.location.href = url
      popup.addEventListener?.('load', () => { try { popup.print() } catch { /* PDF工具栏仍可打印 */ } }, { once: true })
      const cleanup = window.setInterval(() => { if (popup.closed) { URL.revokeObjectURL(url); window.clearInterval(cleanup) } }, 1000)
    } else {
      const anchor = document.createElement('a')
      anchor.href = url; anchor.download = `approval-${id}.pdf`; anchor.click()
      window.setTimeout(() => URL.revokeObjectURL(url), 60000)
      if (options.print) throw new Error('浏览器阻止了打印窗口，已下载PDF，请打开后打印')
    }
  } catch (error) { if (popup) popup.close(); throw error }
}
