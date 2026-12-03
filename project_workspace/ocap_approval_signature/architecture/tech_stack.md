<file_header>
  <author_agent>system-architect</author_agent>
  <timestamp>2026-12-03T12:54:47+08:00</timestamp>
  <project_name>ocap_approval_signature</project_name>
  <version>1.0.0</version>
  <input_files><file>requirements/requirements_spec.md</file><file>requirements/user_stories.md</file><file>architecture/architecture_design.md</file><file>architecture/module_design.md</file></input_files>
  <phase>PHASE_04</phase>
  <status>APPROVED</status>
</file_header>

# 技术栈与风险

## 技术选型表

| 类别 | 选型/版本出处 | 新增/沿用 | 理由与关联REQ | 风险 |
|---|---|---|---|---|
| 后端框架 | Django >=5.2,<6.0；DRF >=3.15,<4.0，`backend/requirements.txt:1/2` | 沿用 | 同一审批事务/鉴权；398/400/085 | PM探测当前本机Django5.1.15低于声明；本轮不改全局依赖，CI/目标按声明5.2验证；禁止6.x迁移 |
| 数据存储 | 既有MySQL；测试SQLite，画像P1/P4及`backend/config/test_settings.py` | 沿用 | JSON笔画及OneToOne模板，事务复制；400/401/086 | SQLite不代表MySQL锁行为；并发版本测试+目标预检 |
| 图像/PDF | Pillow >=11.3,<13.0，`backend/requirements.txt:10`；本机 `pip show Pillow`=11.3.0、MIT-CMU | 沿用，无新包 | 固定笔画PNG和中文栅格A4；399/403/404 | PDF不支持文字选择；中文字体为运行前提 |
| 中文字体 | 部署配置APPROVAL_PDF_FONT_PATH，或检测现有CJK系统字体；字体版本未知，不捆绑字体 | 新增配置，使用系统已有文件 | 防乱码/纸面可读；403/404 | Linux是否有字体未知，部署必须预检；不得从Windows复制字体入库 |
| Web | Vue ^3.5.13、Element Plus ^2.8.7、axios ^1.7.9，`frontend/package.json` | 沿用 | Pointer画布、本人确认、认证Blob；398～404 | 弹窗拦截/PDF浏览器差异，提供下载后打印退路 |
| 小程序 | uni-app/uni-mp-weixin ^3.0.0-4060620250520001、Vue ^3.5.13，`miniprogram/package.json` | 沿用 | 现有Vue组件+公开画布/文件接口；398～404 | 真机原生canvas层级、触摸坐标、文件菜单；SDK构建版本不自动升级 |
| 测试 | Django test runner；vitest ^2.1.9、Vue Test Utils ^2.4.6、jsdom ^25.0.1（两端package.json） | 沿用 | 30AC及两端API契约 | jsdom不能证明真实微信绘图/打印；manual单列 |
| PDF检查工具 | PM本地已可用pypdf/fitz，仅用于验收，不进入产品requirements | 验收工具沿用，版本未核实 | 解析页数/纸张及渲染PNG | 工具不等于产品依赖，不为工具缺失自动安装 |
| 运行/交付 | gunicorn/systemd + nginx静态Web，tar快照，画像P7 | 沿用 | 最小部署影响 | 本轮无部署授权；小程序发布单列 |

无新增第三方产品依赖，无外部签字存储、浏览器服务器或认证签章服务。Pillow版本/许可来自本机只读 `python -m pip show Pillow`；其PDF功能另据[官方PDF文档](https://pillow.readthedocs.io/en/stable/handbook/image-file-formats.html#pdf)（访问2026-12-03）核对。不宣称本机未安装的版本已验证，也不查询/升级依赖。

## 技术风险

| 级别 | 风险 | 缓解措施 |
|---|---|---|
| High | 缺失中文字体仍导出“成功”乱码PDF | 字体配置/候选探测、中文样张渲染预检，缺失明确503，绝不默认西文字体继续；E1列环境准备 |
| High | 签字/模板处理成功但审批或财务回调失败 | 同一数据库事务包含动作快照、模板主动保存、审批推进与回调；异常回滚测试，不先写公开文件 |
| High | 旧客户端/直接服务调用绕过签字，或者跨级重试误处理下一步 | 服务层强制确认+签字，step_order乐观检查和现有锁；旧测试调用适配新契约，禁止运行时免签开关 |
| High | 公开单据、admin/User同号或文件链接泄露签字 | 每次受限时间线/PDF同一权限；模板仅本人；Bearer主体类型明确，无静态URL/query token |
| Medium | 大单全部页驻内存导致Pi资源耗尽 | 单页绘制/私有临时PDF逐页追加并释放图像，完全成功后响应；大明细压力样张，异常删除临时输出，不截断内容 |
| Medium | 同账户两端保存/删除/复用竞争 | User锁统一顺序、UUID版本/expected_version，冲突409刷新并再次确认；动作保存深副本 |
| Medium | 小程序首页直批与真机原生canvas层级 | 首页导航详情统一签字；详情内展开画布而非普通覆盖浮层，唯一canvas-id/disable-scroll；真机manual |
| Medium | 撤回重提修改同一主体正文，导致旧签字出现在新正文上 | 首次成功签字同时固定实例document_snapshot；PDF正文/明细用该轮快照，状态和动作标明实际当前情况；新实例独立采集。不承诺整份PDF字节永久一致或认证存证 |
| Medium | 本机Django版本与声明不符/Windows测试编码及路径 | 使用PM记录基线，版本差异如实报告；手写迁移且不使用6.x；CI声明版本验证，不擅自装全局依赖 |
| Low | 微信文件菜单不等于已送达打印机 | 文案仅下载/打开/保存指引；Web下载退路；真实打印列人工验收 |
| Low | 账号合并后模板冲突或历史签名误改 | 注册用户引用custom迁移，主模板优先/UUID刷新，动作签名及签字人快照保持原样 |
