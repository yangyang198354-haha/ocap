# OCAP 短信认证配置

在[阿里云号码认证服务控制台](https://dypns.console.aliyun.com/)开通「短信认证服务」，在「参数配置」中选择当前可用的赠送签名，核对赠送模板。普通短信服务的套餐不能抵扣该接口的调用量。详见[个人开发者接入指南](https://help.aliyun.com/zh/pnvs/use-cases/sms-verify-for-individual-developers)。

OCAP 生成验证码并在本地核验。专用 RAM 用户只需 [`dypns:SendSmsVerifyCode`](https://help.aliyun.com/zh/pnvs/developer-reference/api-dypnsapi-2017-05-25-sendsmsverifycode) 权限，资源范围为 `*`。不要给客户端下发密钥，勿提交真实配置。

## 必填环境变量

更新服务器后端服务读取的 `backend/.env`，替换原来的 `SMS_GATEWAY_BACKEND`，避免重复定义。同一网关服务于所有短信验证码用途。

```dotenv
SMS_GATEWAY_BACKEND=aliyun_pnvs
ALIYUN_ACCESS_KEY_ID=<RAM 用户的 AccessKey ID>
ALIYUN_ACCESS_KEY_SECRET=<对应的 AccessKey Secret>
ALIYUN_SMS_SIGN_NAME=<赠送签名名称，不带方括号>
```

后端直接读取进程环境变量。手动运行管理命令时也需先加载这些变量。更新后端代码、在其虚拟环境中安装 `backend/requirements.txt` 中的依赖，在 `backend/` 运行 `python manage.py check`，检查通过后重启后端服务。该检查不会发短信，也不能验证远端权限、余额或签名是否有效。

## 可选配置

以下为[赠送模板](https://help.aliyun.com/zh/pnvs/user-guide/sms-authentication-service)的默认映射。若控制台与下表一致，无需填写。普通短信网关的 `ALIYUN_SMS_TEMPLATE_CODE` 对此网关无效。

| 环境变量 | 默认值 | 用途 |
|---|---|---|
| `ALIYUN_SMS_TEMPLATE_BIND_PHONE` | `100004` | 首次绑定 |
| `ALIYUN_SMS_TEMPLATE_CHANGE_PHONE` | `100002` | 换绑时的原号码和新号码 |
| `ALIYUN_SMS_TEMPLATE_LOGIN` | `100001` | 登录 |
| `ALIYUN_SMS_TEMPLATE_REGISTER` | `100001` | 注册 |
| `ALIYUN_SMS_TEMPLATE_CANCEL` | `100005` | 注销前验证已绑定号码 |
| `ALIYUN_SMS_TEMPLATE_TTL_MINUTES` | `5` | 短信显示的有效分钟数，须与 `code.sms.ttl_seconds` 一致 |

修改红枫号直接使用赠送的验证绑定手机号模板 `100005`，无需配置新模板。验证码用途为 `MAPLE_CHANGE`，与注销验证码分开核验。

模板参数为 `code` 和 `min`。请保持默认的 6 位数字验证码和 5 分钟有效期，除非业务配置也同步调整。密码找回使用邮箱。

## 验证与排查

- 先在控制台设置消费预警。正式联调时用自己的中国大陆手机号从绑定页发码并提交验证，真实短信会产生费用。在控制台「发送记录」中核对回执，接口受理成功不保证最终送达。
- `core.E004` 提示网关名、缺失配置项或 SDK 导入失败。`core.E001` 提示短信有效期不一致。
- `SMS_UNAVAILABLE` 时检查 RAM 授权、服务开通情况、签名模板和余额。`CODE_RATE_LIMITED` 时等待限流窗口结束。发送失败或超时后需重新获取验证码。
- 本地开发可使用 `SMS_GATEWAY_BACKEND=console`，该模式只模拟发送。真实网关会禁用测试命令 `showcode`。
