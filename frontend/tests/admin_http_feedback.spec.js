import { describe, expect, it } from 'vitest'
import { adminHttp, http } from '@/shared/http'

function failedRequest(client, status, data = {}) {
  return client.get('/fixture', {
    adapter: async () => {
      const error = new Error('Request failed with status code ' + status)
      error.response = { status, data }
      throw error
    }
  })
}

describe('管理端请求错误提示', () => {
  it('缺少接口文案时给出中文提示，保留状态码', async () => {
    await expect(failedRequest(adminHttp, 404)).rejects.toMatchObject({ status: 404, message: '未找到该资源' })
    await expect(failedRequest(adminHttp, 503)).rejects.toThrow('服务暂时不可用，请稍后重试')
  })

  it('保留业务错误和用户端原有提示', async () => {
    const body = { code: 'FORBIDDEN', message: '无权查看该资料' }
    await expect(failedRequest(adminHttp, 403, body)).rejects.toMatchObject(body)
    await expect(failedRequest(http, 404)).rejects.toThrow('Request failed with status code 404')
  })
})
