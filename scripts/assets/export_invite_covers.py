"""Export the approved HTML prototype's SVG components using Chrome and Playwright."""
import base64
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "frontend/src/assets/invite"
MINI = ROOT / "miniprogram/pages/invite/static"
SERVER = ROOT / "backend/apps/residency/covers"

RENDER = """async ([theme, kind, layout]) => {
  const share = layout === 'share'
  const svg = new DOMParser().parseFromString(
    cover(theme, kind === 'owner', kind === 'welcome'), 'image/svg+xml'
  ).documentElement
  const canvas = document.createElement('canvas')
  canvas.width = share ? 500 : layout === 'poster' ? 1020 : 680
  canvas.height = share ? 400 : layout === 'poster' ? 570 : 380
  if (share) {
    // Fit the background independently so the logo and both lines stay in view.
    svg.setAttribute('viewBox', '0 0 250 200')
    const bg = svg.querySelector('image')
    bg.setAttribute('preserveAspectRatio', 'xMinYMid slice')
    bg.setAttribute('width', '250')
    bg.setAttribute('height', '200')
  }
  svg.setAttribute('width', canvas.width)
  svg.setAttribute('height', canvas.height)
  const image = new Image()
  image.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(new XMLSerializer().serializeToString(svg))
  await image.decode()
  canvas.getContext('2d').drawImage(image, 0, 0)
  return canvas.toDataURL('image/jpeg', layout === 'poster' ? .94 : .82).split(',')[1]
}"""


def main():
    for folder in (SERVER, WEB, MINI):
        folder.mkdir(exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome")
        page = browser.new_page()
        page.goto((ROOT / "project_workspace/ocap/design/invite-preview.html").as_uri())
        for theme in ("bento", "terminal", "neon"):
            for kind in ("owner", "resident", "welcome"):
                name = f"{theme}-{kind}.jpg"
                for layout, folder in (("web", WEB), ("share", MINI), ("poster", SERVER)):
                    if kind == "welcome" and layout != "web":
                        continue
                    data = page.evaluate(RENDER, [theme, kind, layout])
                    (folder / name).write_bytes(base64.b64decode(data))
                if kind == "welcome":
                    (MINI / name).write_bytes((WEB / name).read_bytes())
        browser.close()


if __name__ == "__main__":
    main()
