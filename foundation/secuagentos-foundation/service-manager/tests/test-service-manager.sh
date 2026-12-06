#!/bin/sh
set -eu
ROOT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
BIN="$ROOT_DIR/secuagentos-service-manager"
STATE_DIR=$(mktemp -d)
trap 'rm -rf "$STATE_DIR"' EXIT
export SECUAGENTOS_STATE_DIR="$STATE_DIR"

$BIN register test-agent '/opt/test-agent/run'
$BIN register test-agent '/opt/test-agent/run'
$BIN status test-agent | grep -q 'state=REGISTERED'
$BIN list | grep -q 'test-agent'
[ "$(wc -l < "$STATE_DIR/services/registry" | tr -d ' ')" = "1" ]
if $BIN register 'bad/name' '/bin/true' 2>/dev/null; then
  echo 'invalid service name unexpectedly accepted' >&2
  exit 1
fi
if $BIN register empty '' 2>/dev/null; then
  echo 'empty service command unexpectedly accepted' >&2
  exit 1
fi
echo 'Service Manager smoke test: PASS'
