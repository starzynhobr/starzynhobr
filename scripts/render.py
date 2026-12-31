"""Render the real WebGL island with a fixed 100 ms step, including on slow CI runners."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import subprocess
import sys
from playwright.sync_api import sync_playwright

URL = os.environ.get("CITY_URL", "https://stzlabs.com/devcity")
OUTPUT = Path("assets/devcity.gif")
STAMP = Path("assets/skyline.txt")
LAYOUT = """
<style>
body > :not(#poster) { display:none !important }
#poster { position:fixed; inset:0; background:#091e34; color:#f7fcff; overflow:hidden }
#island { position:absolute; width:100%; height:100%; left:17% }
#panel {position:absolute; inset:0; padding:51px 0 0 52px;
 background:linear-gradient(90deg,#081a2f 0%,#09263c 25%,#0b3044ee 31%,#0c354699 38%,transparent 52%)}
#panel:before {content:""; position:absolute; inset:0;
 background-image:linear-gradient(#8af5ff0c 1px, transparent 1px), linear-gradient(90deg,#8af5ff0c 1px, transparent 1px);
 background-size:34px 34px; mask-image:linear-gradient(90deg,black,transparent 50%); }
#panel > * {position:relative}
#panel header {display:flex; justify-content:flex-start; gap:12px; align-items:center; font-size:16px; font-weight:900; letter-spacing:3px; color:#a1eafa}
#panel strong {display:block; font-size:82px; line-height:1.15; letter-spacing:-3px; font-weight:950; margin:12px 0}
#panel strong span {color:#bfff72}
#panel p {margin:0; font-size:22px; line-height:1.3; font-weight:650; color:#d1e5f2}
#panel b {display:inline-flex; align-items:center; gap:26px; margin-top:28px; padding:13px 22px;
 font-size:20px; font-weight:950; background:#bfff72;color:#092338;border-radius:14px;box-shadow:0 4px #6aaf5a}
</style>
<div id="poster">
<img id="island">
<div id="panel">
<header><svg viewBox="0 0 32 32" width="27" height="27" fill="#bfff72"><rect x="1" y="4" width="13" height="13" rx="3"/><rect x="1" y="19" width="13" height="12" rx="3"/><rect x="16" y="19" width="13" height="12" rx="3"/><rect x="18" y="1" width="13" height="13" rx="3"/></svg>STZ LABS</header>
<strong>Dev<span>City</span></strong>
<p>Commits, releases and downloads<br>shape this island.</p>
<b>Explore in 3D <svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M4 20 19 5M5 5h14v14"/></svg></b>
</div></div>
"""


def render(folder):
    with sync_playwright() as p:
        browser = p.chromium.launch(channel=os.getenv("CITY_BROWSER"), args=["--enable-unsafe-swiftshader"])
        page = browser.new_page(viewport=dict(width=1080, height=408))
        page.on("pageerror", lambda e: print(e))
        page.route("**/api/devcity/snapshot", lambda r: r.fulfill(
            content_type="application/json", body='{"ok":true,"snapshot":' + Path("assets/city.json").read_text(encoding="utf8") + '}'))
        response = page.goto(URL + "?capture")
        assert response.ok
        page.wait_for_function('document.documentElement.dataset.sync==="ok" && window.devCityFrame !== undefined')
        layout = page.evaluate("document.documentElement.dataset.skyline")
        assert layout and layout.count("/") == 5
        stamp = sha256(response.body() + layout.encode() + Path(__file__).read_bytes()).hexdigest()
        if STAMP.exists() and STAMP.read_text().strip() == stamp and OUTPUT.exists() and "--force" not in sys.argv:
            print("Skyline unchanged")
            return
        page.evaluate("html=>document.body.insertAdjacentHTML('beforeend',html)", LAYOUT)
        page.evaluate("document.fonts.ready")
        for i in range(64):
            page.evaluate("""async () => {
                const img = document.querySelector('#island')
                img.src = window.devCityFrame()
                await img.decode()
            }""")
            page.screenshot(path=folder / f"{i:03}.png")
        browser.close()
    subprocess.run([
        "ffmpeg", "-loglevel", "error", "-y", "-framerate", "10", "-i", str(folder / "%03d.png"),
        "-filter_complex", "split[a][b];[a]palettegen=reserve_transparent=0[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle",
        "-loop", "0", str(OUTPUT)
    ], check=True)
    if not 30000 < OUTPUT.stat().st_size < 5_000_000:
        raise ValueError("Unexpected animation size")
    STAMP.write_text(stamp + "\n")


if __name__ == "__main__":
    with TemporaryDirectory() as temp:
        render(Path(temp))
