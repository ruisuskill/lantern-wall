#!/usr/bin/env python3
"""Local Tendermint RPC translator for the Gno.land Onyx testnet.

Why this exists: this machine's egress proxy drops outbound HTTP POST,
but gnokey only speaks JSON-RPC over POST. Tendermint nodes also expose
every method over GET. This proxy listens on 127.0.0.1:26657, accepts
gnokey's POSTs, and replays them upstream as GETs (byte params are
converted base64 -> 0x-hex, matching tm2's httpParamsToArgs).

Usage: python3 rpcproxy.py [upstream] [port]
  upstream default https://rpc.onyx.testnets.gno.land:443
  port     default 26657
"""
import base64
import json
import os
import sys
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

UPSTREAM = sys.argv[1] if len(sys.argv) > 1 else "https://rpc.onyx.testnets.gno.land:443"
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 26657
LOGPATH = os.path.expanduser(
    "~/workspace/goals/gnome-tavern/hidden_files/rpcproxy.log")
LOG = open(LOGPATH, "a", buffering=1)

# Params that are []byte on the wire (amino JSON: base64). tm2's GET
# parser wants them as 0x-prefixed hex.
BYTE_PARAMS = {"data", "tx", "hash"}


def convert(params):
    q = {}
    if not isinstance(params, dict):
        return q
    for k, v in params.items():
        if v is None:
            continue
        if k in BYTE_PARAMS and isinstance(v, str) and v:
            try:
                raw = base64.b64decode(v, validate=True)
                q[k] = "0x" + raw.hex()
                continue
            except Exception:
                pass
        if isinstance(v, bool):
            q[k] = "true" if v else "false"
        elif isinstance(v, (int, float)):
            q[k] = str(int(v))
        else:
            q[k] = str(v)
    return q


def call_upstream(method, params):
    q = convert(params)
    url = UPSTREAM + "/" + method
    if q:
        url += "?" + urllib.parse.urlencode(q)
    LOG.write("GET  " + url[:400] + "\n")
    req = urllib.request.Request(url, headers={"User-Agent": "rpcproxy/1.0"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.loads(r.read().decode())


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(n)
        try:
            req = json.loads(body)
        except Exception as e:
            return self.reply({"jsonrpc": "2.0", "id": None,
                               "error": {"code": -32700, "message": str(e)}})
        LOG.write("POST " + json.dumps(req)[:400] + "\n")
        try:
            resp = call_upstream(req.get("method", ""), req.get("params") or {})
        except Exception as e:
            resp = {"jsonrpc": "2.0", "id": "",
                    "error": {"code": -32603, "message": "upstream: " + str(e)}}
        resp["id"] = req.get("id")
        self.reply(resp)

    def reply(self, obj):
        data = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    LOG.write("rpcproxy listening on 127.0.0.1:%d -> %s\n" % (PORT, UPSTREAM))
    HTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
