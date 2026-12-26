#!/usr/bin/env python3
"""Gera static/pdf/<post>.pdf para os posts cujo `pdf:` começa por /pdf/.
Requer: hugo, playwright (e `playwright install chromium`)."""
import functools, http.server, pathlib, re, subprocess, tempfile, threading
from playwright.sync_api import sync_playwright

raiz = pathlib.Path(__file__).resolve().parent.parent


class Silencioso(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


with tempfile.TemporaryDirectory() as tmp:
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Silencioso, directory=tmp))
    url = f"http://127.0.0.1:{srv.server_port}/"
    subprocess.run(["hugo", "--quiet", "-s", str(raiz), "-d", tmp, "--baseURL", url], check=True)
    publico = re.search(r"baseURL = '(.*?)'", (raiz / "hugo.toml").read_text())[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        for md in sorted((raiz / "content/posts").glob("*.md")):
            m = re.search(r'^pdf: "/pdf/(.+)"', md.read_text(), re.M)
            if not m:
                continue
            page.goto(f"{url}posts/{md.stem}/")
            page.evaluate("([a, b]) => document.querySelectorAll('.cita a').forEach(e => { e.href = e.textContent = e.textContent.replace(a, b) })", [url, publico])
            page.evaluate("document.fonts.ready")
            page.pdf(path=str(raiz / "static/pdf" / m[1]), prefer_css_page_size=True)
            print("static/pdf/" + m[1])
        browser.close()
    srv.shutdown()
