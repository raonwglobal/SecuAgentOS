#!/bin/sh
set -eu
ROOT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/../../.." && pwd)
KEY_FILE="$ROOT_DIR/tools/vm/root-authorized-keys"
BUILD="$ROOT_DIR/tools/vm/build.sh"
INSTALLER="$ROOT_DIR/tools/vm/installer/build-installer-v2.sh"

test -s "$KEY_FILE"
grep -q '^ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIBGWE3QL/ViOACZfhw/L7hi4bIocaUlgAguef9bdAkCh magnox@cBook.local$' "$KEY_FILE"
command -v ssh-keygen >/dev/null 2>&1
ssh-keygen -lf "$KEY_FILE" >/dev/null
grep -q '^disable_root: false$' "$BUILD"
grep -q '/root/.ssh/authorized_keys' "$BUILD"
grep -q 'PermitRootLogin prohibit-password' "$BUILD"
grep -q 'PasswordAuthentication no' "$BUILD"
grep -q 'ssh.service' "$BUILD"
grep -q 'ROOT_PASSWORD_HASH' "$BUILD"
grep -q 'usermod -p' "$INSTALLER"
grep -q 'root-authorized-keys' "$INSTALLER"
grep -q '00-secuagentos-root-key.conf' "$INSTALLER"
echo 'SecuAgentOS root SSH key provisioning contract: PASS'
