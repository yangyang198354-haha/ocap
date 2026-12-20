const fs = require('node:fs')
const path = require('node:path')
const { spawnSync } = require('node:child_process')
const { checkComponentScripts } = require('./check-components.cjs')
const { checkComponentStyles } = require('./check-wxss.cjs')

const root = path.resolve(__dirname, '..')
const output = path.join(root, 'dist', 'build', 'mp-weixin')
const buildDir = path.dirname(output)
const projectConfig = 'project.config.json'
const appConfig = 'app.json'

function publish(source, destination) {
  if (fs.existsSync(destination) && fs.readFileSync(source).equals(fs.readFileSync(destination))) return
  fs.renameSync(source, destination)
}

function publishFiles(source, destination, skip = []) {
  fs.mkdirSync(destination, { recursive: true })
  for (const entry of fs.readdirSync(source, { withFileTypes: true })) {
    if (skip.includes(entry.name)) continue
    const staged = path.join(source, entry.name)
    const target = path.join(destination, entry.name)
    if (entry.isDirectory()) publishFiles(staged, target)
    else if (entry.isFile()) publish(staged, target)
  }
}

function build() {
  fs.mkdirSync(buildDir, { recursive: true })
  const stage = fs.mkdtempSync(path.join(buildDir, '.mp-weixin-'))
  try {
    const existingConfig = path.join(output, projectConfig)
    if (fs.existsSync(existingConfig)) fs.copyFileSync(existingConfig, path.join(stage, projectConfig))
    const result = spawnSync(process.execPath, [
      path.join(__dirname, 'uni.cjs'), 'build', '-p', 'mp-weixin', ...process.argv.slice(2)
    ], { cwd: root, stdio: 'inherit', env: { ...process.env, UNI_OUTPUT_DIR: stage } })
    if (result.error) throw result.error
    if (result.status !== 0) return result.status ?? 1

    const app = JSON.parse(fs.readFileSync(path.join(stage, appConfig), 'utf8'))
    if (!Array.isArray(app.pages) || !app.pages.length) throw new Error('微信小程序构建缺少页面配置')
    checkComponentStyles(stage)
    checkComponentScripts(stage)
    publishFiles(stage, output, [appConfig, 'project.private.config.json'])
    publish(path.join(stage, appConfig), path.join(output, appConfig))
    console.log(`已更新微信开发者工具项目目录 ${output}`)
    return 0
  } finally {
    const resolvedBuildDir = fs.realpathSync(buildDir)
    const resolvedStage = fs.realpathSync(stage)
    if (path.dirname(resolvedStage) === resolvedBuildDir && path.basename(resolvedStage).startsWith('.mp-weixin-')) {
      fs.rmSync(resolvedStage, { recursive: true, force: true })
    }
  }
}

try {
  process.exitCode = build()
} catch (error) {
  console.error(error.message)
  process.exitCode = 1
}
