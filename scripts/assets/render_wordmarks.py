"""Export the Vue wordmark for native WeChat images using Playwright and Chrome."""
import json
from pathlib import Path
import subprocess

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "miniprogram/static/login"

# Render the actual component without loading the app or starting an HTTP server.
SSR = """
import { createServer } from 'vite'
import { createSSRApp, h } from 'vue'
import { renderToString } from 'vue/server-renderer'
const vite = await createServer({ server: { middlewareMode: true, hmr: false }, logLevel: 'silent' })
try {
  const { default: Wordmark } = await vite.ssrLoadModule('/src/brand/BrandWordmark.vue')
  const result = {}
  for (const theme of ['bento', 'neon', 'terminal', '']) {
    result[theme] = await renderToString(createSSRApp(() => h(Wordmark, { theme })))
  }
  console.log(JSON.stringify(result))
} finally {
  await vite.close()
}
"""


def main():
    markup = json.loads(subprocess.check_output(
        ["node", "--input-type=module", "-e", SSR], cwd=ROOT / "frontend", encoding="utf-8"
    ))
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        page = browser.new_page(device_scale_factor=2)
        for theme, svg in markup.items():
            colors = {"dark": "#18244a", "light": "#fff"} if not theme else {theme: "inherit"}
            for key, color in colors.items():
                filename = f"{key}-wordmark.png" if theme else f"name-{key}.png"
                page.set_content(f'<style>svg {{ display:block; width:436px; color:{color} }}</style>{svg}')
                page.locator("svg").screenshot(path=OUT / filename, omit_background=True)
        browser.close()


if __name__ == "__main__":
    main()
