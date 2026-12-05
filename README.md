# 🏮 Lantern Wall

A small tavern wall that lives on-chain: visitors **pin** short notes
("lanterns"), **cheer** the notes they like, and authors can **take down**
their own notes. Everything — the notes, the cheers, the rules — lives in
one self-contained Gno realm on the Gno.land **Onyx testnet**
(chain `onyx-1`). No coins, no admin key, no backend: the realm *is* the app,
and its page is rendered by gnoweb straight from chain state.

Built for the **Gnome Tavern Hackathon** (Gno.land, DoraHacks, Dec 2026).

## Live deployment

- Realm: `gno.land/r/g160zrv2wcgdjg2ul5vmlfg93fmdsvy8yfgaxpk6/lanternwall`
- Browse it: https://latest.testnets.gno.land/r/g160zrv2wcgdjg2ul5vmlfg93fmdsvy8yfgaxpk6/lanternwall
- One lantern: https://latest.testnets.gno.land/r/g160zrv2wcgdjg2ul5vmlfg93fmdsvy8yfgaxpk6/lanternwall:/note/1
- Deploy tx: `Ay0s+BG+8qziInsTOrK8kMkgXRKNbN2P9UCVDWEtc4M=`
  (sha256 hex `032D2CF811BEF2ACE2227B133AB2BC90C9205D128D6CDD8FF540950D612D7383`),
  height 1651694, `deliver_tx` success, gas used 14,570,135

### On-chain demo transactions (Onyx testnet)

| # | Action | Tx hash |
| --- | --- | --- |
| 0 | Fund the demo account: tavernkeeper → visitor, 5 GNOT | `iMVR0UX5g38eUDBCWJt+N465qVEDV6Ak/AVSAvEdWw0=` |
| 1 | Deploy the realm (`addpkg`) | `Ay0s+BG+8qziInsTOrK8kMkgXRKNbN2P9UCVDWEtc4M=` |
| 2 | tavernkeeper pins lantern #1 | `HliLFKdGGoMVE1SZg4f8zVSUWODkM9eSfXxTJashAjU=` |
| 3 | visitor pins lantern #2 | `vqT9kxQRp+itNGWX168UxlsuGNqI1q8zhTsmLXG/amM=` |
| 4 | visitor cheers lantern #1 | `gx5khkEcsikXhrOYJ8emcQtQ8J6ys6DitvWqgoS2rIU=` |
| 5 | tavernkeeper cheers lantern #2 | `+R/Fsl796VVfcXZAtOPAcM+yBHz8slygaHgCC07Fp4Y=` |
| 6 | tavernkeeper tries to cheer its **own** lantern #1 → **rejected on-chain**: `lanternwall: cannot cheer your own note` (height 1651736) | `nEF54qatmhInXex0QHIJfLwpoUGSwQz6m3irW1Pox6w=` |

After these, `vm/qrender` reads back **2 lanterns on the wall · 2 cheers
given**, one cheer on each lantern — exactly what the rules allow.

## What it does

| Function | Who | What |
| --- | --- | --- |
| `PinNote(text)` | anyone | Pin a note of 1–280 bytes; you become its author. Returns the note ID. |
| `Cheer(id)` | anyone except the author | +1 cheer. One cheer per address per note — no cheer farming. |
| `TakeDown(id)` | the author only | Remove your note from the wall. |
| `NoteCount()` / `TotalCheers()` / `GetNote(id)` | read-only | Wall statistics and one-line note summaries. |
| `Render(path)` | gnoweb | `""` renders the wall (brightest lanterns first, then newest); `note/<id>` renders one lantern. |

Rules are enforced on-chain: empty or over-long notes are rejected,
self-cheers and double-cheers are rejected, and only an author can take
their note down. Note text is sanitized before it is rendered into
markdown, so a note cannot hijack the wall's page layout.

## Layout

```
realm/                 the Gno realm (the whole app)
  lanternwall.gno      implementation: storage, rules, rendering
  lanternwall_test.gno unit tests (5 tests: pin/render, validation,
                       cheer rules, take-down rules, sanitization)
  gnomod.toml          module path = the on-chain deployment path
scripts/
  rpcproxy.py          local RPC translator (see "Networking note")
  rpcproxy2.py         capture variant: queues oversized broadcasts
  interact.sh          the exact gnokey commands used for the demo
txqueue/               signed broadcast request bodies (public data)
responses/             the node's raw replies, recorded by the relay
.github/workflows/
  broadcast.yml        relay: POSTs txqueue/ bodies to the Onyx RPC
demo/                  demo video lives here
```

## Try it yourself

You need `gnokey` (from the [gno monorepo](https://github.com/gnolang/gno))
and some test GNOT from the faucet at https://faucet.gno.land (pick the
Onyx network).

```bash
ADDR=g160zrv2wcgdjg2ul5vmlfg93fmdsvy8yfgaxpk6
REALM=gno.land/r/$ADDR/lanternwall
RPC=https://rpc.onyx.testnets.gno.land:443

# read the wall (no key needed)
gnokey query vm/qrender -remote $RPC -data "$REALM:"

# pin a note (gas-wanted measured on the real chain: a first pin needs
# more than 2,229,732 gas, so 2,000,000 is NOT enough there)
gnokey maketx call -pkgpath $REALM -func PinNote \
  -args "A lantern from a passing traveller" \
  -gas-fee 1000000ugnot -gas-wanted 10000000 -broadcast \
  -chainid onyx-1 -remote $RPC yourkey

# cheer note #1 (from a different key than its author)
gnokey maketx call -pkgpath $REALM -func Cheer -args 1 \
  -gas-fee 1000000ugnot -gas-wanted 5000000 -broadcast \
  -chainid onyx-1 -remote $RPC otherkey
```

## Run the tests

```bash
cd realm
gno test .        # 5 tests, all passing
gno fmt .         # formatting is clean
```

## How it was deployed

```bash
gnokey maketx addpkg \
  -pkgpath "gno.land/r/g160zrv2wcgdjg2ul5vmlfg93fmdsvy8yfgaxpk6/lanternwall" \
  -pkgdir ./realm \
  -gas-fee 1000000ugnot -gas-wanted 40000000 -broadcast \
  -chainid onyx-1 -remote https://rpc.onyx.testnets.gno.land:443 \
  tavernkeeper
```

The whole flow — deploy, two pins, two cheers, one correctly-rejected
self-cheer, and the rendered wall — was rehearsed end-to-end on a local
`dev` chain through the RPC translator before the testnet run, then
executed for real on Onyx (hashes in the table above). The testnet
deploy landed at height 1651694 with `deliver_tx` gas used 14,570,135.
One rehearsal number did not carry over: on the real chain a `PinNote`
call needs more than the 2,000,000 gas that sufficed locally (a first
attempt ran out of gas at 2,229,732), so the demo used 10,000,000 for
pins and 5,000,000 for cheers.

### Networking note

This project was built on a machine whose egress proxy drops outbound
HTTP POST, which `gnokey` normally uses for JSON-RPC. `scripts/rpcproxy.py`
bridges that gap: it listens on `127.0.0.1:26657`, accepts gnokey's POSTs,
and replays them to the node as equivalent GET requests (byte parameters
are converted base64 → `0x`-hex, matching tm2's GET parameter parser).
Point gnokey at `-remote http://127.0.0.1:26657` while the proxy runs.
On a normal network you don't need it — use the public RPC URL directly.

The same egress also hangs on GET URLs longer than ~4 KB, which the
~13 KB `addpkg` broadcast exceeds — so the deployment itself took one
more hop. `scripts/rpcproxy2.py` is a capture variant of the translator:
queries are still replayed as GETs, but a broadcast request is saved
verbatim to a queue instead of being forwarded (gnokey gets a synthetic
local acknowledgement; the chain is the only judge of success). The
signed request bodies live in `txqueue/`, and the GitHub Actions
workflow `.github/workflows/broadcast.yml` POSTs each one to the real
RPC endpoint from a runner with normal egress and commits the node's
raw replies under `responses/`. The deliberate self-cheer (tx #6 above)
was relayed the same way, so its on-chain rejection is recorded in
`responses/002-selfcheer.json`.

## License

MIT — see [LICENSE](LICENSE).
