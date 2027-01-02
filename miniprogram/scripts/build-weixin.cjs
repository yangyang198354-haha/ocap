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

// 仅移出新构建中不存在的文件，保留开发者工具私有配置，旧文件可从包外取回。
function archiveStaleFiles(stage) {
  if (!fs.existsSync(output)) return
  const parent = fs.realpathSync(buildDir)
  if (fs.realpathSync(output) !== path.join(parent, 'mp-weixin')) throw new Error('微信输出目录异常')
  let archive
  function scan(relative) {
    for (const entry of fs.readdirSync(path.join(output, relative), { withFileTypes: true })) {
      const name = path.join(relative, entry.name)
      if (entry.isSymbolicLink()) throw new Error('微信输出目录含链接：' + name)
      if (entry.isDirectory()) { scan(name); continue }
      if (!entry.isFile() || name === 'project.private.config.json' || fs.existsSync(path.join(stage, name))) continue
      if (!archive) archive = fs.mkdtempSync(path.join(buildDir, '.previous-weixin-'))
      const target = path.join(archive, name)
      fs.mkdirSync(path.dirname(target), { recursive: true })
      fs.renameSync(path.join(output, name), target)
    }
  }
  scan('')
  if (archive) console.log('旧构建残留已移到 ' + archive)
}

function checkPersonalRelease(dir) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const file = path.join(dir, entry.name)
    if (entry.isDirectory()) {
      checkPersonalRelease(file)
    } else if (/\.(js|json|wxml)$/.test(entry.name) &&
      /\/cyber\/|cyberTranscribe|赛博宇宙|getRecorderManager/.test(fs.readFileSync(file, 'utf8'))) {
      throw new Error(`个人主体包检测到问答或录音功能，请移走旧产物并重新构建：${file}`)
    }
  }
}

function checkInvitePackage(dir, app) {
  const pkg = (app.subPackages || app.subpackages || []).find(p => p.root.replace(/\/$/, '') === 'pages/invite')
  if (!pkg?.pages.includes('index') || app.pages.includes('pages/invite/index')) {
    throw new Error('邀请页未正确分包')
  }
  for (const theme of ['bento', 'terminal', 'neon']) {
    for (const kind of ['owner', 'resident', 'welcome']) {
      const name = `${theme}-${kind}.jpg`
      if (!fs.statSync(path.join(dir, pkg.root, 'static', name)).isFile()) throw new Error('邀请图缺失：' + name)
      if (fs.existsSync(path.join(dir, 'static', 'invite', name))) throw new Error('主包仍含邀请图片：' + name)
    }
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
    const configPath = path.join(stage, projectConfig)
    const config = JSON.parse(fs.readFileSync(configPath, 'utf8'))
    config.setting = { ...config.setting, urlCheck: true }
    fs.writeFileSync(configPath, JSON.stringify(config, null, 2) + '\n')
    const privatePath = path.join(output, 'project.private.config.json')
    if (fs.existsSync(privatePath) && JSON.parse(fs.readFileSync(privatePath, 'utf8')).setting?.urlCheck === false) {
      console.warn('开发者工具私有配置覆盖了域名校验，请在真机验收前开启校验')
    }
    checkComponentStyles(stage)
    checkComponentScripts(stage)
    checkPersonalRelease(stage)
    checkInvitePackage(stage, app)
    archiveStaleFiles(stage)
    publishFiles(stage, output, [appConfig, 'project.private.config.json'])
    publish(path.join(stage, appConfig), path.join(output, appConfig))
    checkPersonalRelease(output)
    checkInvitePackage(output, app)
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
