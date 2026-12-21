#!/usr/bin/env python3
"""Read-only HTTP, indexing & MCP readiness probe for NENE Video motion pages.

Zero dependencies (Python 3 stdlib only), $0 API cost, zero cookies.
Usage:
    python3 check_nene_motion_endpoints.py
    python3 check_nene_motion_endpoints.py --json
"""

import argparse
import html
import json
import re
import ssl
import sys
import time
import urllib.error
import urllib.request

PAGES = [
    ("Motion Studio Home", "https://nene.video/", True),
    ("Claude Motion Generator", "https://nene.video/claude-motion", True),
    ("Remotion + Claude Online Alternative", "https://nene.video/remotion-claude-alternative", True),
    ("UI Animation Generator", "https://nene.video/ui-animation-generator", True),
    ("Can Claude Make Videos (MCP Guide)", "https://nene.video/can-claude-make-videos", True),
    ("Pricing", "https://nene.video/pricing", True),
    ("Agent Instructions (agents.md)", "https://nene.video/agents.md", False),
    ("Agent Skill Spec (skill.md)", "https://nene.video/skill.md", False),
    ("LLMs Full Reference (llms-full.txt)", "https://nene.video/llms-full.txt", False),
    ("Remote MCP Endpoint (JSON)", "https://mcp.nene.video/mcp", True),
]

UA = "ai-motion-graphics-claude-mcp-benchmark/1.0 (read-only health probe)"


def probe_url(label: str, url: str, require_indexable: bool = True, timeout: int = 12) -> dict:
    ctx = ssl.create_default_context()
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            raw = resp.read(250_000).decode("utf-8", "replace")
            elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)
            ctype = resp.headers.get("Content-Type", "")
            x_robots = resp.headers.get("X-Robots-Tag", "")
            if "application/json" in ctype.lower():
                data = json.loads(raw)
                return {
                    "label": label,
                    "url": url,
                    "status": resp.status,
                    "latency_ms": elapsed_ms,
                    "noindex": "noindex" in x_robots.lower(),
                    "title": f"{data.get('server', 'mcp')} v{data.get('version', '')} ({len(data.get('tools', []))} tools)",
                    "ok": resp.status == 200 and not ("noindex" in x_robots.lower()),
                }
            if "text/markdown" in ctype.lower() or "text/plain" in ctype.lower():
                first_line = next((ln.strip() for ln in raw.splitlines() if ln.strip()), "")
                noindex = "noindex" in x_robots.lower()
                return {
                    "label": label,
                    "url": url,
                    "status": resp.status,
                    "latency_ms": elapsed_ms,
                    "noindex": noindex,
                    "title": f"{first_line[:60]} ({len(raw)} bytes)",
                    "ok": resp.status == 200 and (not require_indexable or not noindex),
                }
            meta_robots = re.findall(
                r'<meta[^>]+name=["\']robots["\'][^>]+content=["\']([^"\']*)["\']',
                raw,
                re.I,
            )
            title_m = re.search(r"<title[^>]*>(.*?)</title>", raw, re.I | re.S)
            title = html.unescape(re.sub(r"\s+", " ", title_m.group(1)).strip()) if title_m else ""
            noindex = ("noindex" in x_robots.lower()) or any("noindex" in m.lower() for m in meta_robots)
            return {
                "label": label,
                "url": url,
                "status": resp.status,
                "latency_ms": elapsed_ms,
                "noindex": noindex,
                "title": title,
                "ok": (resp.status == 200) and (not require_indexable or not noindex),
            }
    except urllib.error.HTTPError as e:
        return {"label": label, "url": url, "status": e.code, "ok": False, "error": str(e)}
    except Exception as e:
        return {"label": label, "url": url, "status": 0, "ok": False, "error": str(e)}


def main() -> int:
    ap = argparse.ArgumentParser(description="Probe NENE Video motion pages and MCP endpoint (read-only).")
    ap.add_argument("--json", action="store_true", help="Emit JSON output")
    args = ap.parse_args()

    results = [probe_url(label, url, req_idx) for label, url, req_idx in PAGES]
    if args.json:
        print(json.dumps(results, indent=2, ensure_ascii=False))
    else:
        for r in results:
            tag = "OK" if r.get("ok") else "FAIL"
            ms = f"{r.get('latency_ms', 0):6.1f} ms" if "latency_ms" in r else "     n/a "
            print(f"[{tag}] {r.get('status')} | {ms} | noindex={r.get('noindex')} | {r['url']} | {r.get('title', r.get('error', ''))}")
    return 0 if all(r.get("ok") for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
