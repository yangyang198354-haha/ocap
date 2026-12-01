# 信息公开文章互动

文章详情底部展示阅读人数、文章点赞数、留言与回复总数。仅已登录且有效的用户可查看和操作已发布文章；下线或草稿文章的所有互动接口均返回 404。

- 阅读按文章及用户去重，详情正文加载成功后登记一次；重复刷新、翻页不增加同一用户的阅读数。历史阅读不回填，从功能启用后累计。
- 文章、留言和回复均可点赞及取消，同一用户对同一目标最多保留一条点赞记录。请求使用目标状态而非切换命令，重试不重复计数。
- 留言支持纯文本、换行和 Unicode 表情，长度 1–1000 字符。Web 提供快捷表情选择器，发送失败保留输入。HTML 按普通文字显示。
- 任意留言或回复均可继续回复。界面按根留言平铺显示该主题内的回复，标明被回复者，避免深层嵌套挤压手机行宽。
- 显示作者公开昵称（未设置则使用既有用户标识）、用户资料链接、发布时间；不返回手机号、邮箱等私人信息。
- 根留言与主题回复分别分页，默认每页 20 条，最大 50 条，按 ID 倒序。Web 支持加载更多。
- 账号合并时迁移留言及互动记录，合并重复阅读和点赞。

## API

以下路径统一在 `/api/v1` 下；部署在子路径时由现有网关映射为 `/ocap/api/v1`。沿用用户端 Bearer 令牌。

| 方法 | 路径 | 请求或说明 |
|---|---|---|
| GET | `/info/posts/{post_id}/engagement` | 读取统计 |
| POST | `/info/posts/{post_id}/read` | 登记阅读，返回统计 |
| PUT | `/info/posts/{post_id}/like` | `{ "liked": true/false }`，返回统计 |
| GET | `/info/posts/{post_id}/comments` | `page`、`page_size`，不传 `thread_id` 查询根留言；传根留言 ID 查询该主题内全部层级的回复 |
| POST | `/info/posts/{post_id}/comments` | `{ "body": "支持😊", "parent_id": null或被回复留言ID }`，201，返回 `comment` 及 `engagement` |
| PUT | `/info/posts/{post_id}/comments/{comment_id}/like` | `{ "liked": true/false }`，返回该留言 |

统计包含 `read_count`、`like_count`、`comment_count`、当前用户 `liked`。留言包含 `id`、`body`、`author: {id, name}`、`created_at`、`parent_id`、`root_id`、`reply_to: {id, name}`、`like_count`、`liked`、`reply_count`。分页包含 `count`、`page`、`page_size`、`results`。

Web 与小程序 API 封装均已补齐；本次新增交互界面位于 Web 用户端。原文章详情响应保持兼容。

## 数据库与验证

手写迁移 `content.0006_post_engagement` 新增阅读、文章点赞、留言、留言点赞四张表，不改写原文章。MySQL 下将新留言表设为 utf8mb4，保证四字节表情可保存，不依赖数据库默认字符集。部署时须随本次后端代码执行迁移后再发布新前端。回滚迁移会删除互动数据，已有留言时需先备份并确认。

验证使用 `config.test_settings`（SQLite 及外部服务替身），另以开启真实迁移的临时 SQLite 数据库验证 0006 正向及反向迁移。相关测试覆盖权限、下线隔离、跨文章回复隔离、重复点赞、回复分页、多层回复、表情、文本转义、账号合并及前后端请求契约。浏览器检查覆盖三个主题与手机、桌面、4K 宽度。
