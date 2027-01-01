"""UVWeb: serve tracked static files without checking out or running repository code."""
import argparse
import hashlib
import html
import json
import mimetypes
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote, unquote, urlsplit

WEB = Path(__file__).parent / "web"
if not WEB.is_dir():
    WEB = Path(__file__).resolve().parents[1] / "docs"
CACHE = Path(os.environ.get("UVWEB_CACHE", Path.home() / ".cache" / "uvweb"))
HOST = "127.0.0.1"
LOCK = threading.Lock()
SERVERS = {}
MIME = {".mjs": "text/javascript", ".js": "text/javascript", ".wasm": "application/wasm"}


def git(folder, *args):
    return subprocess.run(
        ["git", "-C", str(folder), *args], check=True, capture_output=True, timeout=120,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_ALLOW_PROTOCOL": "https:ssh"},
    ).stdout


def repository(slug):
    if not re.fullmatch(r"[a-zA-Z0-9-]+/[a-zA-Z0-9_.-]+", slug) or slug.split("/")[1] in (".", ".."):
        raise ValueError("Use a GitHub owner/repository.")
    return "https://github.com/" + slug + ".git"


def refs(remote):
    lines = git(CACHE, "ls-remote", "--symref", remote, "HEAD", "refs/heads/*", "refs/tags/*")
    names, default = [], "HEAD"
    for line in lines.decode().splitlines():
        value, name = line.split("\t")
        if value.startswith("ref: refs/heads/"):
            default = value.split("/", 2)[2]
        elif name != "HEAD" and not name.endswith("^{}"):
            names.append(name.split("/", 2)[2])
    return {"default": default, "names": names}


def files_at(folder, sha):
    result = {}
    for item in git(folder, "ls-tree", "-rz", sha).split(b"\0"):
        if not item:
            continue
        metadata, path = item.split(b"\t", 1)
        mode, _, oid = metadata.decode().split()
        if mode in ("100644", "100755"):
            result[path.decode(errors="replace")] = oid
    return result


def snapshot(slug, ref, cached):
    remote = repository(slug)
    if not ref or ref.startswith("-") or any(c in ref for c in ":*?[\x00\\ \n\r\t"):
        raise ValueError("Invalid branch, tag or commit.")
    key = hashlib.sha256((slug + "\0" + ref).encode()).hexdigest()
    folder = CACHE / key
    if not cached:
        folder.mkdir(mode=0o700, exist_ok=True)
        if not (folder / "HEAD").exists():
            git(folder, "init", "--bare", "-q")
        git(folder, "fetch", "--no-tags", "--depth=1", remote, ref)
        sha = git(folder, "rev-parse", "--verify", "FETCH_HEAD^{commit}").decode().strip()
        git(folder, "update-ref", "refs/uvweb/latest", sha)
    elif not (folder / "HEAD").exists():
        raise ValueError("No cached copy of this branch yet.")
    sha = git(folder, "rev-parse", "--verify", "refs/uvweb/latest").decode().strip()
    return folder, sha, files_at(folder, sha)


def select_files(files, path):
    if path.startswith("/") or ".." in path.split("/") or "\\" in path:
        raise ValueError("Choose a directory inside this repository.")
    if path.lower().endswith((".html", ".htm")):
        if path not in files:
            raise ValueError("HTML file not found on this ref.")
        # Standalone previews expose only the requested file, never its siblings.
        return {"index.html": files[path]}
    prefix = path.rstrip("/") + "/" if path else ""
    return {name[len(prefix):]: oid for name, oid in files.items() if name.startswith(prefix)}


class Handler(BaseHTTPRequestHandler):
    def valid(self):
        return self.headers.get("Host") == f"{HOST}:{self.server.server_port}"

    def log_message(self, *args):
        pass

    def reply(self, body, mime="application/json", status=200):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        if isinstance(self, Dashboard):
            self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        if not self.valid():
            return self.send_error(403)
        path = unquote(urlsplit(self.path).path)
        if not path.startswith(self.server.prefix):
            return self.send_error(404)
        name = path[len(self.server.prefix):]
        if not name or name.endswith("/"):
            name += "index.html"
        if name not in self.server.files:
            return self.send_error(404)
        content = self.server.files[name]
        if self.server.prefix == "/":
            body = content.read_bytes()
            if name == "index.html":
                start = html.escape(self.server.start_url, quote=True)
                body = body.replace(b'data-local="false"', f'data-local="true" data-start="{start}"'.encode())
        else:
            body = git(self.server.folder, "cat-file", "blob", content)
        mime = MIME.get(Path(name).suffix.lower()) or mimetypes.guess_type(name)[0]
        self.reply(body, mime or "application/octet-stream")


def launch(data):
    slug = data["slug"]
    remote = repository(slug)
    if data.get("action") == "refs":
        return refs(remote)
    ref, path = data["ref"], data.get("path", "")
    folder, sha, files = snapshot(slug, ref, data.get("cached", False))
    if data.get("expected") and data["expected"] != sha:
        raise ValueError("The cached branch changed. Browse HTML files again.")
    if data.get("action") == "list":
        return {"sha": sha, "files": [name for name in files if name.lower().endswith((".html", ".htm"))]}
    selected = select_files(files, path)
    if "index.html" not in selected:
        return {"missing": True}
    key = (slug, sha, path)
    if key not in SERVERS:
        if len(SERVERS) >= 24:
            raise ValueError("Stop an existing preview before starting another.")
        server = ThreadingHTTPServer((HOST, 0), Handler)
        server.folder, server.files = folder, selected
        server.prefix = "/" + secrets.token_urlsafe(20) + "/"
        threading.Thread(target=server.serve_forever, daemon=True).start()
        SERVERS[key] = server
    server = SERVERS[key]
    return {"url": f"http://{HOST}:{server.server_port}{server.prefix}", "sha": sha}


class Dashboard(Handler):
    def do_POST(self):
        if (not self.valid() or self.path != "/api" or self.headers.get("X-UVWeb") != "1"
                or self.headers.get("Origin") != "http://" + self.headers["Host"]):
            return self.send_error(403)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 8192:
                return self.send_error(400)
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict) or not all(isinstance(v, (str, bool)) for v in data.values()):
                raise ValueError("Invalid request.")
            with LOCK:
                if data.get("action") == "stop":
                    for key, server in list(SERVERS.items()):
                        if data["url"] == f"http://{HOST}:{server.server_port}{server.prefix}":
                            server.shutdown()
                            server.server_close()
                            del SERVERS[key]
                    result = {}
                else:
                    result = launch(data)
            self.reply(result)
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            self.reply({"error": str(exc)}, status=400)
        except (OSError, subprocess.SubprocessError):
            self.reply({"error": "Git failed. Check the URL, ref and GitHub credentials, or open a cached copy."}, status=502)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", nargs="?", help="GitHub repository or tree URL")
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument("--no-open", action="store_true")
    parser.add_argument("--version", action="version", version="UVWeb 0.1.0")
    args = parser.parse_args()
    if not shutil.which("git"):
        parser.error("Install Git first.")
    CACHE.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        server = ThreadingHTTPServer((HOST, args.port), Dashboard)
    except (OSError, OverflowError) as exc:
        parser.error(f"{exc}. Try --port 0 for a free port.")
    server.prefix = "/"
    server.start_url = args.url or ""
    server.files = {p.name: p for p in WEB.iterdir() if p.is_file() and not p.name.startswith(".")}
    url = f"http://{HOST}:{server.server_port}/"
    if args.url:
        url += "#run=" + quote(args.url, safe="")
    print(url, flush=True)
    if not args.no_open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        for preview in list(SERVERS.values()):
            preview.server_close()
