#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
本地转发代理 —— 给「卡通图生成工作台.html」用
作用：1) 绕过浏览器 CORS 限制；2) 让 API Key 只存在本机浏览器里，不落到公网页面。
用法：python3 prompt-proxy.py          （默认 http://127.0.0.1:8787）
      python3 prompt-proxy.py 8790     （换端口）
零依赖，只用 Python 标准库。
"""

import json
import socket
import sys
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8787

# 只允许转发到这三家，防止被当成任意网站的中转（SSRF）
ALLOW_HOSTS = {
    "ark.cn-beijing.volces.com",      # 火山方舟 · 豆包 Seedream
    "dashscope.aliyuncs.com",         # 阿里云百炼 · 通义万相
    "api-inference.modelscope.cn",    # 魔搭 ModelScope · 免费通道
}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # 静音默认日志
        pass

    def _send(self, code, payload):
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self._cors()
        self.end_headers()
        self.wfile.write(raw)

    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.send_header("Access-Control-Max-Age", "86400")

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Content-Length", "0")
        self._cors()
        self.end_headers()

    def do_GET(self):
        if self.path.rstrip("/") in ("/health", ""):
            self._send(200, {"ok": True, "service": "prompt-proxy", "port": PORT})
        else:
            self._send(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        if self.path.rstrip("/") != "/relay":
            self._send(404, {"ok": False, "error": "not found"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            url = payload["url"]
            method = (payload.get("method") or "POST").upper()
            headers = payload.get("headers") or {}
            body = payload.get("body")
        except Exception as exc:
            self._send(400, {"ok": False, "error": "bad request: %s" % exc})
            return

        from urllib.parse import urlparse

        host = urlparse(url).hostname or ""
        if host not in ALLOW_HOSTS:
            self._send(403, {"ok": False, "error": "host not allowed: %s" % host})
            return

        data = None
        if body is not None and method != "GET":
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            headers.setdefault("Content-Type", "application/json")

        req = urllib.request.Request(url, data=data, method=method)
        for key, value in headers.items():
            req.add_header(key, value)

        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                text = resp.read().decode("utf-8", "replace")
                self._send(200, {"ok": True, "status": resp.status, "text": text})
        except urllib.error.HTTPError as exc:
            text = exc.read().decode("utf-8", "replace")
            self._send(200, {"ok": True, "status": exc.code, "text": text})
        except (socket.timeout, TimeoutError):
            self._send(200, {"ok": False, "status": 504, "error": "上游超时（180s）", "text": ""})
        except Exception as exc:
            self._send(200, {"ok": False, "status": 502, "error": str(exc), "text": ""})


if __name__ == "__main__":
    print("=" * 52)
    print(" 卡通图生成 · 本地转发代理已启动")
    print(" 地址：http://127.0.0.1:%d" % PORT)
    print(" 健康检查：http://127.0.0.1:%d/health" % PORT)
    print(" 保持这个窗口开着，页面才能出图；Ctrl+C 关闭")
    print("=" * 52)
    try:
        ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        print("\n已关闭。")
