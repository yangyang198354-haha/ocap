const toast = title => uni.showToast({ title, icon: 'none' })

export function failureKind(error) {
  const message = error?.errMsg || error?.message || ''
  if (Number(error?.errno) === 112 || /scope is not declared/i.test(message)) return 'undeclared'
  if (/privacy|隐私/i.test(message)) return 'privacy'
  if (/cancel|取消/i.test(message)) return 'cancel'
  if (/auth|permission|denied|deny|权限/i.test(message)) return 'denied'
  if (/timeout|timed out/i.test(message)) return 'timeout'
  return 'failed'
}

const access = {
  camera: ['图片', '无法使用相机', '请允许微信使用相机，或从相册选择图片。'],
  album: ['图片', '无法访问相册', '请在手机设置中允许微信访问所需照片，或改用拍照。'],
  photo: ['图片', '无法添加图片', '请检查手机设置中微信的相机和照片访问权限。'],
  file: ['文件', '无法选择微信文件', '请检查微信文件访问权限后重试。'],
  save: ['相册写入', '无法保存到相册', '请允许保存到相册，或点击海报长按保存。'],
  clipboard: ['剪贴板', '无法复制', '请检查手机设置中微信的剪贴板权限。'],
  location: ['位置', '无法获取位置', '请允许微信和小程序使用近似位置，也可以继续使用默认地区。']
}

export function showFailure(error, action, fallback) {
  const [label, title, content] = access[action]
  switch (failureKind(error)) {
    case 'cancel': return
    case 'undeclared': return toast(label + '相关的隐私保护配置未生效，请联系管理员')
    case 'privacy': return toast('请先在微信弹窗中同意隐私授权后再试')
    case 'denied': {
      const settings = ['location', 'save', 'camera', 'photo'].includes(action) && typeof uni.openSetting === 'function'
      return uni.showModal({
        title, content, showCancel: settings, confirmText: settings ? '去设置' : '知道了',
        success: ({ confirm }) => {
          if (settings && confirm) uni.openSetting({ fail: () => toast('请在微信中手动打开小程序设置') })
        }
      })
    }
    default: toast(fallback)
  }
}

export function copyText(data, message) {
  if (!data) return toast('没有可复制的内容')
  if (typeof uni.setClipboardData !== 'function') return toast('当前环境不支持复制，请更新微信')
  const fail = error => showFailure(error, 'clipboard', '复制失败，请重试')
  try {
    uni.setClipboardData({
      data: String(data), fail,
      success: () => { if (message) toast(message) }
    })
  } catch (error) { fail(error) }
}

export function chooseChatFile(extension, selected) {
  if (typeof uni.chooseMessageFile !== 'function') return toast('当前环境不支持选择文件，请更新微信')
  const fail = error => showFailure(error, 'file', '选择文件失败，请重试')
  try {
    uni.chooseMessageFile({
      count: 1, type: 'file', extension, fail,
      success: result => {
        const file = result?.tempFiles?.[0]
        if (!file?.path) return toast('未获取到文件，请重新选择')
        selected(file)
      }
    })
  } catch (error) { fail(error) }
}
