// MOD-SIG-06 / IFC-SIG-11：官方uni network-file/file接口，来源见module_design领域出处表。
import { getToken, setToken, apiUrl } from './http'

export function openApprovalPdf(instanceId) {
  return new Promise((resolve, reject) => {
    if (typeof uni.downloadFile !== 'function' || typeof uni.openDocument !== 'function') {
      reject(new Error('此客户端不支持打开PDF，请使用Web端下载后打印')); return
    }
    // [WEB: https://uniapp.dcloud.net.cn/api/request/network-file.html#downloadfile]
    uni.downloadFile({ url: apiUrl(`/approval/instances/${instanceId}/pdf`), timeout: 120000,
      header: { Authorization: `Bearer ${getToken()}` },
      success: result => {
        if (result.statusCode !== 200 || !result.tempFilePath) {
          if (result.statusCode === 401) { setToken(''); uni.reLaunch({ url: '/pages/login/index' }) }
          const messages = { 401: '请重新登录', 403: '无权下载该审批单', 409: '此审批单尚未采集签字', 503: 'PDF暂时无法生成，请联系管理员或稍后重试' }
          reject(new Error(messages[result.statusCode] || 'PDF下载失败，请重试')); return
        }
        // [WEB: https://uniapp.dcloud.net.cn/api/file/file.html#opendocument]
        uni.openDocument({ filePath: result.tempFilePath, fileType: 'pdf', showMenu: true,
          success: () => resolve(), fail: () => reject(new Error('PDF打开失败，请重试或使用Web端下载')) })
      }, fail: () => reject(new Error('PDF下载失败，请重试')) })
  })
}
