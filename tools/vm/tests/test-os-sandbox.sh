#!/bin/bash
set -euo pipefail

PACKAGE=/opt/secuagentos/sandbox-integration-test
HOST_NETNS=$(stat -Lc '%i' /proc/self/ns/net)
UNIT=secuagentos-sandbox-integration-$$
RUNTIME_DIR="$UNIT"
WORK="/run/$RUNTIME_DIR"
cleanup() {
  rm -rf "$PACKAGE" "$WORK"
}
trap cleanup EXIT

install -d -o root -g root -m 0755 "$PACKAGE"
cat > "$PACKAGE/probe" <<'PROBE'
#!/bin/sh
set -eu
test "$(id -u)" -ne 0
printf sandbox > "$PWD/workspace-write"
if touch /etc/secuagentos-sandbox-escape 2>/dev/null; then
  echo "sandbox wrote to protected /etc" >&2
  exit 41
fi
if touch "$PACKAGE_ROOT/package-write" 2>/dev/null; then
  echo "sandbox wrote to read-only package" >&2
  exit 42
fi
inside_netns=$(stat -Lc '%i' /proc/self/ns/net)
test "$inside_netns" != "$HOST_NETNS"
printf 'uid=%s netns=%s\n' "$(id -u)" "$inside_netns"
PROBE
chmod 0755 "$PACKAGE/probe"
chown root:root "$PACKAGE" "$PACKAGE/probe"

output=$(systemd-run --quiet --wait --pipe --collect --unit="$UNIT.service" --service-type=exec \
  --property=DynamicUser=yes --property="RuntimeDirectory=$RUNTIME_DIR" \
  --property=RuntimeDirectoryMode=0700 --property=RuntimeDirectoryPreserve=no \
  --working-directory="$WORK" --setenv="PACKAGE_ROOT=$PACKAGE" \
  --setenv="HOST_NETNS=$HOST_NETNS" \
  --property=NoNewPrivileges=yes --property=ProtectSystem=strict \
  --property=ProtectHome=yes --property=PrivateTmp=yes \
  --property=PrivateDevices=yes --property=ProtectKernelTunables=yes \
  --property=ProtectKernelModules=yes --property=ProtectControlGroups=yes \
  --property=ProtectProc=invisible --property=ProcSubset=pid \
  --property=RestrictNamespaces=yes --property=SystemCallArchitectures=native \
  --property=RestrictSUIDSGID=yes --property=LockPersonality=yes \
  --property=CapabilityBoundingSet= --property=DevicePolicy=closed \
  --property=PrivateNetwork=yes --property=MemoryMax=128M \
  --property=CPUQuota=50% --property=TasksMax=16 \
  --property=RuntimeMaxSec=30 --property=LimitNOFILE=256 \
  --property=UMask=0077 --property=ReadWritePaths="$WORK" \
  --property=BindReadOnlyPaths="$PACKAGE" -- "$PACKAGE/probe")
printf '%s\n' "$output" | grep -q '^uid='
test ! -e "$WORK"
echo "SECUAGENTOS_SANDBOX=READY"
