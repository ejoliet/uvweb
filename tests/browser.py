"""Run the installed tool against a live public branch and a browser-only static host."""
import os
import subprocess
import threading
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from urllib.parse import urljoin
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright, expect

TARGET = "https://github.com/ejoliet/playground/tree/instant-dataset/instant-dataset"
DIFF = "https://github.com/simonw/tools/blob/main/json-diff.html"


def exercise_picker(browser, url, cache, local=False):
    page = browser.new_page(viewport={"width": 390, "height": 844})
    try:
        page.goto(url)
        if local:
            page.locator("#url").fill("simonw/tools")
            page.locator("#run").click()
        else:
            page.goto(url+"#run=https://github.com/simonw/tools/tree/main")
            page.reload()
        page.wait_for_selector("#picker[open], #message.error", timeout=120000)
        expect(page.locator("#picker")).to_be_visible()
        expect(page.locator("iframe")).to_have_count(0)
        checkout = next(p for p in Path(cache).iterdir() if (p / "HEAD").exists() and
                        subprocess.run(["git", "-C", str(p), "cat-file", "-e",
                                        "refs/uvweb/latest:json-diff.html"], capture_output=True).returncode == 0)
        names = subprocess.check_output(["git","-C",str(checkout),"ls-tree","-rz","--name-only",
                                         "refs/uvweb/latest"], text=True).split("\0")
        expected = {p for p in names if p.lower().endswith((".html",".htm"))}
        while page.locator("#more").is_visible():
            page.locator("#more").click()
        options = page.locator("#choices button")
        paths = options.all_text_contents()
        mirror = page.locator("#mirror").is_visible()
        print("Picker", url, len(paths), "Git", len(expected), "mirror", mirror, flush=True)
        assert len(paths)==len(set(paths)) and len(paths)>0
        assert set(paths)==expected, (sorted(expected-set(paths))[:10], sorted(set(paths)-expected)[:10])
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        search = page.locator("#filter")
        search.fill("missing-uvweb-file")
        expect(options).to_have_count(0)
        search.fill("JSON-DIFF.HTML")
        expect(options).to_have_count(1)
        options.first.click()
        frame = page.frame_locator("iframe")
        expect(frame.locator("#json1")).to_be_visible(timeout=60000)
        page.locator("#picker summary").click()
        search.fill("text-diff.html")
        search.press("Enter")
        expect(frame.locator("#text1")).to_be_visible(timeout=60000)
        print("PASS file picker", url, len(paths), "JSON Diff to Text Diff", flush=True)
    except Exception:
        print("Picker status", page.locator("#message").inner_text(), flush=True)
        raise
    finally:
        page.context.close()


def exercise_diff(browser, url, local=False, published=False):
    page = browser.new_page()
    try:
        page.goto(url)
        cards = page.locator("#cards .launchCard")
        expect(cards).to_have_count(3)
        if published:
            # Pages and these tests deploy concurrently. Wait for the updated card.
            deadline = time.monotonic() + 120
            while not cards.filter(has_text="JSON Diff").count() and time.monotonic() < deadline:
                time.sleep(10)
                page.reload()
                expect(cards).to_have_count(3)
        expect(cards.filter(has_text="Roman Timeline")).to_have_count(0)
        cards.filter(has_text="JSON Diff").click()
        expect(page.locator("#url")).to_have_value(DIFF)
        frame = page.frame_locator("iframe")
        frame.locator("#json1").fill('{"rows": 12}', timeout=90000)
        frame.locator("#json2").fill('{"rows": 5, "site": "Palomar"}')
        frame.get_by_role("button", name="Compare", exact=True).click()
        expect(frame.locator(".count-modified")).to_have_text("1")
        expect(frame.locator(".count-added")).to_have_text("1")
        expect(frame.locator(".count-removed")).to_have_text("0")
        if local:
            address = page.locator("iframe").get_attribute("src")
            assert page.request.get(address+"text-diff.html").status == 404
        else:
            if not published:
                # Keep the live test unmodified. Simulate blocked metadata on the static host.
                page.route("https://api.github.com/**", lambda route: route.abort())
            page.goto(url+"#run="+DIFF)
            page.reload()
            expect(page.frame_locator("iframe").locator("#json1")).to_be_visible(timeout=45000)
        print("PASS JSON Diff", url, flush=True)
    finally:
        page.context.close()


def exercise(browser, url, local):
    page = browser.new_page()
    page.on("requestfailed", lambda req: print("Failed request", req.url[:160], req.failure))
    page.on("response", lambda res: print("Asset", res.status, res.url[:160]) if "jsdelivr" in res.url else None)
    page.on("pageerror", lambda err: print("Page error", err))
    page.on("console", lambda msg: print("Browser", msg.text[:300]) if msg.type == "error" else None)
    page.goto(url)
    source = TARGET
    if not local:
        sha = subprocess.check_output(["git","ls-remote","https://github.com/ejoliet/playground.git",
                                       "refs/heads/instant-dataset"], text=True).split()[0]
        source = TARGET.replace("/tree/instant-dataset/", "/tree/"+sha+"/")
    if "#run=" not in url:
        page.locator("#url").fill(source)
        page.locator("#run").click()
    try:
        expect(page.locator("iframe")).to_have_count(1, timeout=90000)
        frame = page.frame_locator("iframe")
        if local:
            address = page.locator("iframe").get_attribute("src")
            assert address.startswith("http://127.0.0.1:")
            assert page.request.get(address+"vendor/sqlite3.wasm").headers["content-type"]=="application/wasm"
            assert page.request.get(address+".git/config").status==404
            assert page.request.post(urljoin(url,"/api"), data={}).status==403
            # Keep the dashboard and its iframe alive, just like the Open button.
            with page.context.expect_page() as opened:
                page.get_by_role("button", name="Open in new tab").click()
            page = opened.value
            page.on("pageerror", lambda err: print("Preview error", err))
            page.wait_for_load_state("domcontentloaded")
            frame = page
        # The HTML is visible before the deferred module installs its handlers.
        frame.locator("#example").evaluate("""async el => {
            const doc = el.ownerDocument
            if (doc.readyState !== 'complete')
                await new Promise(resolve => doc.defaultView.addEventListener('load',resolve,{once:true}))
            if (!el.onclick) throw Error('Example handler did not load')
        }""")
        frame.locator("#example").click(timeout=30000)
        rows = frame.locator("#grid tbody tr")
        expect(rows).to_have_count(12, timeout=25000)
        frame.locator("#facet").select_option("site")
        frame.locator("#buckets button").filter(has_text="Palomar").click()
        expect(rows).to_have_count(5)
        print("PASS", "local" if local else url, "12 example rows, 5 at Palomar", flush=True)
        if local:
            expect(page.locator("#api")).to_be_visible(timeout=30000)
            response = page.eval_on_selector("#api", "async link => (await fetch(link.href)).json()")
            assert len(response["rows"])==5
            print("PASS service worker JSON", flush=True)
        frame.locator("#sqlTab").click()
        frame.locator("#sql").fill("select count(*) as total from data")
        frame.locator("#sqlForm button").click()
        expect(frame.locator("#grid tbody td")).to_have_text("12")
        print("PASS SQL count", flush=True)
    except Exception:
        if local:
            print("Worker state",page.evaluate("""async () => ({
                controlled: !!navigator.serviceWorker.controller,
                active: (await navigator.serviceWorker.getRegistrations()).map(r => r.active?.state)
            })"""))
        print(page.locator("pre").all_text_contents())
        print(page.locator("body").inner_text()[:1100])
        for f in page.frames[1:]:
            print(f.locator("body").inner_text(timeout=2000)[:500])
        raise
    finally:
        page.context.close()


if __name__ == "__main__":
    with urlopen("https://uvweb.626733.xyz/", timeout=20) as live:
        assert b"Preview a GitHub project" in live.read()
        print("PASS HTTPS", live.status, live.url, flush=True)
    server = ThreadingHTTPServer(("127.0.0.1",0), partial(SimpleHTTPRequestHandler,directory="docs"))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    with TemporaryDirectory() as cache, sync_playwright() as driver:
        browser = driver.chromium.launch()
        revision = os.environ.get("GITHUB_SHA")
        package = "git+https://github.com/ejoliet/uvweb@" + revision if revision else "."
        tool = subprocess.Popen(["uvx","--from",package,"uvweb",
                                 TARGET,"--no-open","--port","0"],stdout=subprocess.PIPE,text=True,
                                 env={**os.environ, "UVWEB_CACHE":cache})
        try:
            dashboard = tool.stdout.readline().strip()
            assert dashboard.startswith("http://127.0.0.1:"), dashboard
            exercise_picker(browser, dashboard.split("#")[0], cache, local=True)
            exercise(browser,dashboard,True)
            exercise(browser,f"http://127.0.0.1:{server.server_port}/",False)
            exercise(browser,"https://uvweb.626733.xyz/#run="+TARGET,False)
            exercise_diff(browser, dashboard.split("#")[0], local=True)
            exercise_diff(browser, f"http://127.0.0.1:{server.server_port}/")
            exercise_diff(browser, "https://uvweb.626733.xyz/", published=True)
            exercise_picker(browser, "https://uvweb.626733.xyz/", cache)
        finally:
            tool.terminate()
            tool.wait(timeout=15)
            browser.close()
            server.shutdown()
