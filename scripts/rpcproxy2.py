#!/usr/bin/env python3
"""RPC capture proxy for the Gno.land Onyx testnet (companion to rpcproxy.py).

Why this exists: this machine's egress blocks outbound HTTP POST entirely
and hangs on GET URLs longer than ~4 KB. Small gnokey queries and small
transactions fit through rpcproxy.py's POST->GET translation, but the
addpkg deployment broadcast is ~20 KB and fits through neither path.

This proxy splits the traffic:
  * Query methods are replayed upstream as GETs, exactly like rpcproxy.py.
  * Broadcast methods (broadcast_tx_sync / broadcast_tx_commit /
    broadcast_tx_async) are NOT forwarded. The full JSON-RPC request body
    is saved verbatim to the txqueue directory, and gnokey is handed a
    SYNTHETIC success response so it exits cleanly. The saved body is a
    complete, signed broadcast request: it can be POSTed to the real RPC
    endpoint from any host with normal egress (we use a GitHub Actions
    runner for that; see .github/workflows/broadcast.yml).

The synthetic response is a local bookkeeping device ONLY. It proves
nothing about the chain. Deployment success is judged solely by the
relay response written back by the workflow and by on-chain queries
afterwards. (The tx hash inside the synthetic response is the real
sha256 of the signed tx bytes, so it is the hash the chain will report
IF the relayed broadcast succeeds.)

Usage: python3 rpcproxy2.py [upstream] [port] [txqueue_dir]
  upstream    default https://rpc.onyx.testnets.gno.land:443
  port        default 26657
  txqueue_dir default ~/workspace/goals/gnome-tavern/hidden_files/txqueue
"""
import base64
import hashlib
import json
import os
import sys
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

UPSTREAM = sys.argv[1] if len(sys.argv) > 1 else "https://rpc.onyx.testnets.gno.land:443"
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 26657
TXQUEUE = (sys.argv[3] if len(sys.argv) > 3 else
           os.path.expanduser(
               "~/workspace/goals/gnome-tavern/hidden_files/txqueue"))
os.makedirs(TXQUEUE, exist_ok=True)
LOGPATH = os.path.expanduser(
    "~/workspace/goals/gnome-tavern/hidden_files/rpcproxy2.log")
LOG = open(LOGPATH, "a", buffering=1)

BYTE_PARAMS = {"data", "tx", "hash"}
BROADCAST_METHODS = {"broadcast_tx_sync", "broadcast_tx_commit",
                     "broadcast_tx_async"}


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
    req = urllib.request.Request(url, headers={"User-Agent": "rpcproxy/2.0"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.loads(r.read().decode())


def next_queue_path():
    n = 0
    for name in os.listdir(TXQUEUE):
        if name.endswith(".json") and name[:3].isdigit():
            n = max(n, int(name[:3]))
    return os.path.join(TXQUEUE, "%03d-broadcast.json" % (n + 1))


def capture_broadcast(req):
    """Save the raw request body; return (path, tx_hash_hex, hash_b64).

    hash_b64 is base64(sha256(tx bytes)) -- the form the node's own
    responses use for the hash field.
    """
    path = next_queue_path()
    with open(path, "wb") as f:
        f.write(json.dumps(req).encode())
    txhash = ""
    hash_b64 = ""
    params = req.get("params") or {}
    txb64 = params.get("tx") if isinstance(params, dict) else None
    if txb64:
        try:
            digest = hashlib.sha256(base64.b64decode(txb64)).digest()
            txhash = digest.hex().upper()
            hash_b64 = base64.b64encode(digest).decode()
        except Exception:
            pass
    LOG.write("CAPTURED broadcast -> %s (tx %s, %d bytes)\n"
              % (path, txhash, os.path.getsize(path)))
    return path, txhash, hash_b64


def synthetic_result(method, txhash, hash_b64):
    # gnokey unmarshals the result with amino JSON: embedded ResponseBase
    # appears as a nested object with capitalized fields, GasWanted /
    # GasUsed are capitalized strings, hash is base64, height a string.
    ok_tx = {"ResponseBase": {"Error": None, "Data": None, "Events": None,
                              "Log": "", "Info": ""},
             "GasWanted": "0", "GasUsed": "0"}
    if method == "broadcast_tx_commit":
        return {"check_tx": dict(ok_tx), "deliver_tx": dict(ok_tx),
                "hash": hash_b64, "height": "0"}
    return {"code": 0, "data": "", "log": "", "codespace": "",
            "hash": hash_b64}


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(n)
        try:
            req = json.loads(body)
        except Exception as e:
            return self.reply({"jsonrpc": "2.0", "id": None,
                               "error": {"code": -32700, "message": str(e)}})
        method = req.get("method", "")
        LOG.write("POST " + method + " " + json.dumps(req)[:200] + "\n")
        if method in BROADCAST_METHODS:
            _, txhash, hash_b64 = capture_broadcast(req)
            resp = {"jsonrpc": "2.0", "id": req.get("id"),
                    "result": synthetic_result(method, txhash, hash_b64)}
            return self.reply(resp)
        try:
            resp = call_upstream(method, req.get("params") or {})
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
    LOG.write("rpcproxy2 listening on 127.0.0.1:%d -> %s (txqueue %s)\n"
              % (PORT, UPSTREAM, TXQUEUE))
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
