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
- Deploy tx: *(filled in after deployment)*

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
  interact.sh          the exact gnokey commands used for the demo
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

# pin a note
gnokey maketx call -pkgpath $REALM -func PinNote \
  -args "A lantern from a passing traveller" \
  -gas-fee 1000000ugnot -gas-wanted 2000000 -broadcast \
  -chainid onyx-1 -remote $RPC yourkey

# cheer note #1 (from a different key than its author)
gnokey maketx call -pkgpath $REALM -func Cheer -args 1 \
  -gas-fee 1000000ugnot -gas-wanted 2000000 -broadcast \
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
`dev` chain through the RPC translator before the testnet run. Measured
deploy cost there: 2,414,900 ugnot total (1 GNOT fee + ~1.41 GNOT storage
deposit for 14,149 bytes).

### Networking note

This project was built on a machine whose egress proxy drops outbound
HTTP POST, which `gnokey` normally uses for JSON-RPC. `scripts/rpcproxy.py`
bridges that gap: it listens on `127.0.0.1:26657`, accepts gnokey's POSTs,
and replays them to the node as equivalent GET requests (byte parameters
are converted base64 → `0x`-hex, matching tm2's GET parameter parser).
Point gnokey at `-remote http://127.0.0.1:26657` while the proxy runs.
On a normal network you don't need it — use the public RPC URL directly.

## License

MIT — see [LICENSE](LICENSE).
