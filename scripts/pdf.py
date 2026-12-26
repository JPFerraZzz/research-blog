#!/usr/bin/env python3
"""Gera os PDF: dos posts cujo `pdf:` começa por /pdf/ e dos relatórios em reports/.
Requer: hugo, playwright (e `playwright install chromium`)."""
import functools, http.server, pathlib, re, shutil, subprocess, tempfile, threading
from playwright.sync_api import sync_playwright

raiz = pathlib.Path(__file__).resolve().parent.parent


class Silencioso(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def campo(md):
    m = re.search(r'^pdf: "/(.+)"', md.read_text(), re.M)
    return m and m[1]


with tempfile.TemporaryDirectory() as trab:
    trab = pathlib.Path(trab)
    fonte, tmp = trab / "site", trab / "public"
    tmp.mkdir()
    shutil.copytree(raiz, fonte, ignore=shutil.ignore_patterns(".git", "public", "themes", "propostas", "*.deb"))
    # um relatório em reports/<post>.md substitui o post só para gerar o PDF
    alvos = {md.stem: campo(md) for md in (raiz / "content/posts").glob("*.md") if (campo(md) or "").startswith("pdf/")}
    for md in (raiz / "reports").glob("*.md"):
        shutil.copy(md, fonte / "content/posts" / md.name)
        alvos[md.stem] = campo(md)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Silencioso, directory=str(tmp)))
    url = f"http://127.0.0.1:{srv.server_port}/"
    subprocess.run(["hugo", "--quiet", "-s", str(fonte), "-d", str(tmp), "--baseURL", url], check=True)
    publico = re.search(r"baseURL = '(.*?)'", (raiz / "hugo.toml").read_text())[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        for nome, destino in sorted(alvos.items()):
            page.goto(f"{url}posts/{nome}/")
            page.evaluate("([a, b]) => document.querySelectorAll('.cita a').forEach(e => { e.href = e.textContent = e.textContent.replace(a, b) })", [url, publico])
            page.evaluate("document.fonts.ready")
            page.pdf(path=str(raiz / "static" / destino), prefer_css_page_size=True)
            print("static/" + destino)
        browser.close()
    srv.shutdown()
