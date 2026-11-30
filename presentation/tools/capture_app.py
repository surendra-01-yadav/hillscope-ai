"""Capture genuine HillScope AI screenshots from the running app (localhost:5173) via headless Chrome + CDP."""
import asyncio
import base64
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import websockets

OUT = Path(__file__).resolve().parents[1] / "assets" / "screens"
OUT.mkdir(parents=True, exist_ok=True)
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PROFILE = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT.parent / "_chrome_profile"
W, H, DPR = 1600, 900, 1.5


class CDP:
    def __init__(self, ws):
        self.ws, self.i = ws, 0

    async def send(self, method, **params):
        self.i += 1
        mid = self.i
        await self.ws.send(json.dumps({"id": mid, "method": method, "params": params}))
        while True:
            msg = json.loads(await self.ws.recv())
            if msg.get("id") == mid:
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                return msg.get("result", {})

    async def js(self, expr):
        r = await self.send("Runtime.evaluate", expression=expr, awaitPromise=True, returnByValue=True)
        return r.get("result", {}).get("value")

    async def shot(self, name):
        r = await self.send("Page.captureScreenshot", format="png")
        (OUT / f"{name}.png").write_bytes(base64.b64decode(r["data"]))
        print("saved", name)

    async def wait_for(self, expr, timeout=60):
        t = time.time()
        while time.time() - t < timeout:
            if await self.js(expr):
                return True
            await asyncio.sleep(1)
        return False


CLICK_TEXT = """(t => { const el = [...document.querySelectorAll('button, a, [role=menuitem], li')]
  .filter(e => e.textContent.includes(t)).sort((a,b) => a.textContent.length - b.textContent.length)[0];
  if (el) { el.scrollIntoView(); el.click(); return el.textContent.trim().slice(0, 80) } return false })(%s)"""


async def main():
    proc = subprocess.Popen([CHROME, "--headless=new", f"--remote-debugging-port=9333", f"--user-data-dir={PROFILE}",
                             f"--window-size={W},{H}", "--enable-unsafe-swiftshader", "--use-angle=swiftshader",
                             "--ignore-gpu-blocklist", "about:blank"])
    try:
        for _ in range(30):
            try:
                tabs = json.loads(urllib.request.urlopen("http://127.0.0.1:9333/json").read())
                break
            except Exception:
                time.sleep(0.5)
        page = next(t for t in tabs if t["type"] == "page")
        async with websockets.connect(page["webSocketDebuggerUrl"], max_size=2 ** 28) as ws:
            c = CDP(ws)
            await c.send("Page.enable")
            await c.send("Emulation.setDeviceMetricsOverride", width=W, height=H, deviceScaleFactor=DPR, mobile=False)
            await c.send("Page.navigate", url="http://localhost:5173/#map")
            await asyncio.sleep(10)
            await c.shot("01_home")
            await c.js("document.querySelector('[data-testid=locations-button]').click()")
            await asyncio.sleep(1.5)
            await c.js("(() => { const m = document.querySelector('[data-testid=locations-menu]');"
                       " const b = m && [...m.querySelectorAll('button')].find(x => /sub-basin/i.test(x.textContent) && x.textContent.length < 20);"
                       " if (b) b.click(); })()")
            await asyncio.sleep(1)
            await c.js("(() => { const m = document.querySelector('[data-testid=locations-menu]');"
                       " const t = m && [...m.querySelectorAll('*')].find(x => x.children.length === 0 && /Tehri/.test(x.textContent));"
                       " if (t) t.scrollIntoView({block: 'center'}); })()")
            await asyncio.sleep(1)
            await c.shot("02_locations")
            ok = await c.js(CLICK_TEXT % json.dumps("Tehri"))
            print("tehri clicked", ok)
            await asyncio.sleep(6)
            await c.shot("03_aoi_selected")
            await c.js("document.querySelector('[data-testid=header-run]').click()")
            await asyncio.sleep(4)
            await c.shot("04_running")
            done = await c.wait_for("!!document.querySelector('[data-testid=aoi-anomaly-list]')", 240)
            print("results", done)
            await asyncio.sleep(8)
            await c.shot("05_results")
            await c.js("(() => { const l = document.querySelector('[data-testid=aoi-anomaly-list]');"
                       " const b = l && l.querySelector('button, li, [role=button]'); if (b) b.click(); })()")
            await asyncio.sleep(7)
            await c.shot("06_investigation")
            await c.js("document.querySelector('[data-testid=layers-button]')?.click()")
            await asyncio.sleep(2)
            await c.shot("07_layers")
            html = await c.js("document.querySelector('[data-testid=layer-panel]')?.innerText || ''")
            (OUT / "layer_panel.txt").write_text(html or "", encoding="utf-8")
            for tab in ("Validate", "Analysis", "Reports"):
                ok = await c.js("(t => { const n = document.querySelector('nav[aria-label=Primary]');"
                                " const e = n && [...n.querySelectorAll('a,button')].find(x => x.textContent.trim() === t);"
                                " if (e) { e.click(); return true } return false })(%s)" % json.dumps(tab))
                print(tab, ok)
                await asyncio.sleep(6)
                await c.shot(f"08_{tab.lower()}")
    finally:
        proc.terminate()


asyncio.run(main())
