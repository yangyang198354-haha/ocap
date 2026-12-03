// 平铺源码布局的跨平台uni CLI入口；不复制源码或改变依赖版本。
const path = require('node:path')
const { spawnSync } = require('node:child_process')
const root = path.resolve(__dirname, '..')
const cli = require.resolve('@dcloudio/vite-plugin-uni/bin/uni.js')
const result = spawnSync(process.execPath, [cli, ...process.argv.slice(2)], {
  cwd: root, stdio: 'inherit', env: { ...process.env, UNI_INPUT_DIR: root }
})
if (result.error) { console.error(result.error.message); process.exit(1) }
process.exit(result.status ?? 1)
