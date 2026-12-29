"""Run the installed tool against a live public branch and a browser-only static host."""
import subprocess
import threading
from urllib.request import urlopen
from urllib.parse import urljoin
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright, expect

TARGET = "https://github.com/ejoliet/playground/tree/instant-dataset/instant-dataset"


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
    with sync_playwright() as driver:
        browser = driver.chromium.launch()
        tool = subprocess.Popen(["uvx","--from","git+https://github.com/ejoliet/uvweb","uvweb",
                                 TARGET,"--no-open","--port","0"],stdout=subprocess.PIPE,text=True)
        try:
            dashboard = tool.stdout.readline().strip()
            assert dashboard.startswith("http://127.0.0.1:"), dashboard
            exercise(browser,dashboard,True)
            exercise(browser,f"http://127.0.0.1:{server.server_port}/",False)
            exercise(browser,"https://uvweb.626733.xyz/#run="+TARGET,False)
        finally:
            tool.terminate()
            tool.wait(timeout=15)
            browser.close()
            server.shutdown()
