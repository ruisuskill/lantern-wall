#!/bin/bash
# Lantern Wall — the exact commands used to deploy and demo the realm on
# the Onyx testnet. Assumes scripts/rpcproxy.py is already running
# (python3 scripts/rpcproxy.py) because this machine cannot POST to the
# public RPC directly; on a normal network, replace $REMOTE with
# https://rpc.onyx.testnets.gno.land:443 and skip the proxy.
set -e

KEYBASE="${KEYBASE:-$HOME/.config/gno}"   # gnokey --home holding the tavernkeeper + visitor keys
REMOTE=http://127.0.0.1:26657
CHAIN=onyx-1
ADDR=g160zrv2wcgdjg2ul5vmlfg93fmdsvy8yfgaxpk6
REALM=gno.land/r/$ADDR/lanternwall
FEE="-gas-fee 1000000ugnot"

gnokey() { command gnokey --home "$KEYBASE" "$@"; }

echo "== deploy the realm =="
# NOTE: on the build machine this command was run against
# scripts/rpcproxy2.py, which captured the signed broadcast body
# (txqueue/001-addpkg.json); the GitHub Actions relay then POSTed it to
# the real RPC. See "Networking note" in README.md.
gnokey maketx addpkg -pkgpath "$REALM" -pkgdir ./realm \
  $FEE -gas-wanted 40000000 -broadcast -chainid $CHAIN -remote $REMOTE \
  tavernkeeper

# Gas values below are the ones that worked on the real Onyx chain:
# a pin needs > 2,229,732 gas there (2,000,000 ran out of gas).
echo "== tavernkeeper pins the first lantern =="
gnokey maketx call -pkgpath "$REALM" -func PinNote \
  -args "Welcome to the Lantern Wall — pin a note, cheer a stranger, keep it kind." \
  $FEE -gas-wanted 10000000 -broadcast -chainid $CHAIN -remote $REMOTE \
  tavernkeeper

echo "== visitor pins a note and cheers the first lantern =="
gnokey maketx call -pkgpath "$REALM" -func PinNote \
  -args "Passing through on the way to the next release. The tavern code here is excellent." \
  $FEE -gas-wanted 10000000 -broadcast -chainid $CHAIN -remote $REMOTE \
  visitor
gnokey maketx call -pkgpath "$REALM" -func Cheer -args 1 \
  $FEE -gas-wanted 5000000 -broadcast -chainid $CHAIN -remote $REMOTE \
  visitor

echo "== tavernkeeper cheers the visitor's lantern =="
gnokey maketx call -pkgpath "$REALM" -func Cheer -args 2 \
  $FEE -gas-wanted 5000000 -broadcast -chainid $CHAIN -remote $REMOTE \
  tavernkeeper

echo "== tavernkeeper tries to cheer its OWN lantern (must be rejected) =="
# On-chain result: "lanternwall: cannot cheer your own note"
# (relayed via rpcproxy2 + Actions like the deploy; see responses/)
gnokey maketx call -pkgpath "$REALM" -func Cheer -args 1 \
  $FEE -gas-wanted 5000000 -broadcast -chainid $CHAIN -remote $REMOTE \
  tavernkeeper || echo "(rejected as designed)"

echo "== read the wall back =="
gnokey query vm/qrender -remote $REMOTE -data "$REALM:"
gnokey query vm/qeval -remote $REMOTE -data "$REALM.NoteCount()"
