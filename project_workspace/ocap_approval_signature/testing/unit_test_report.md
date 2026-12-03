<file_header>
  <author_agent>test-engineer</author_agent>
  <timestamp>2026-12-03T16:18:26+08:00</timestamp>
  <project_name>ocap_approval_signature</project_name>
  <version>1.0.0</version>
  <input_files><file>testing/test_plan.md</file><file>requirements/user_stories.md</file><file>development/implementation_plan.md</file></input_files>
  <phase>PHASE_07</phase>
  <status>APPROVED</status>
</file_header>

## 摘要

2026-12-03本地Python3.12/Django5.1.15/Pillow11.3、SQLite内存库和两端vitest/jsdom。新unit共9条，total=pass9+fail0+skip0+blocked0+not_testable0=9；通过率9/(9+0+0)=100%。后端unit全层269=268pass+0fail+1skip+0blocked+0not_testable，通过率268/268=100%，相对基线零新增失败。**本层门控：PASSED（baseline）**。

本机Django低于项目声明5.2，未声称5.2已验证，不安装或修改全局依赖。两端画布边界使用测试context，不代表真机。

## 执行输出

backend：`PYTHONUTF8=1 PYTHONIOENCODING=utf-8 python manage.py test tests.unit.test_approval_signature --settings=config.test_settings --verbosity 1`，日志`backend/var/signature-d-unit.log`：

```text
Ran 7 tests in 0.041s
OK
```

backend：`python manage.py test tests.unit --settings=config.test_settings --verbosity 0`（同上环境），`signature-d-unit-all.log`：

```text
Ran 269 tests in 4.085s
OK (skipped=1)
```

Web：`npm.cmd test -- tests/approval_signature.spec.js tests/button_system.spec.js --reporter=dot`，`signature-d-web.log`：

```text
tests/approval_signature.spec.js (10 tests)
tests/button_system.spec.js (5 tests)
Test Files  2 passed (2)
Tests  15 passed (15)
```

其中新unit为TC-UNIT-7301，其他新测试按int/e2e归类，button5是旧回归。小程序新spec `npm.cmd test -- tests/approval_signature.spec.js --reporter=dot`，`signature-d-mini.log`：

```text
Test Files  1 passed (1)
Tests  7 passed (7)
```

其中新unit为TC-UNIT-7401，其余按int/e2e归类，不重复计数。

## 分项结果

| TC | AC | 描述 | 结果 | 位置 |
|---|---|---|---|---|
| TC-UNIT-7001 | 382-04 | 规范化与独立副本 | PASS | backend/tests/unit/test_approval_signature.py |
| TC-UNIT-7002 | 382-03 | 空白、单击、原地重复、短线拒绝 | PASS | 同上 |
| TC-UNIT-7003 | 382-03 | 非有限/布尔/字符串/越界/巨整数拒绝 | PASS | 同上 |
| TC-UNIT-7004 | 382-03 | 严格字段、版本、笔数/点数资源上限 | PASS | 同上 |
| TC-UNIT-7005 | 383-02 | 实际PNG有笔迹且区域外白底 | PASS | 同上 |
| TC-UNIT-7006 | 386-05 | 缺中文字体明确PDF_FONT_UNAVAILABLE | PASS | 同上 |
| TC-UNIT-7007 | 386-05 | 底层图像分配失败明确PDF_EXPORT_FAILED | PASS | 同上 |
| TC-UNIT-7301 | 382-04 | 真实指针事件坐标缩放/清空/禁用 | PASS | frontend/tests/approval_signature.spec.js |
| TC-UNIT-7401 | 382-02/04 | 真实touch事件/组件尺寸测量/清空 | PASS | miniprogram/tests/approval_signature.spec.js |

## 与基线对比

后端unit无失败；1个既有skip保留，未增加skip。初次TC-UNIT-7005将Pillow线段端点单像素强假设为黑色，实际栅格端点覆盖不保证；改为已知笔迹区域最小像素为黑、远处白底的独立期望后复跑通过。此为测试断言问题，非产品缺陷，仅修1轮。没有mock被测校验或渲染逻辑；只在失败路径注入PIL图像分配错误。

## 失败汇总

无新增产品缺陷，无BLOCKED。PM另已独立unit全层269核对一致。报告定稿后测试保持冻结。
