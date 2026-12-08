#!/usr/bin/env bash
# Run from the ImmortalWrt source root, after feeds update/install.
set -euo pipefail
pkg=feeds/packages/utils/ttyd
mf="$pkg/Makefile"
pf="$pkg/patches/110-run-libuv-loop-directly.patch"
[[ -f "$mf" ]] || { echo 'ttyd feed missing; run from source root after feeds install' >&2; exit 1; }
grep -qx 'PKG_VERSION:=1.7.7' "$mf" || { echo 'Unexpected ttyd version; inspect upstream before patching' >&2; exit 1; }
if [[ -f "$pf" ]] && grep -qx 'PKG_RELEASE:=2' "$mf" && grep -Fq '+  uv_run(server->loop, UV_RUN_DEFAULT);' "$pf"; then
  echo 'ttyd 1.7.7-r2 compatibility patch already present'; exit 0
fi
grep -qx 'PKG_RELEASE:=1' "$mf" || { echo 'Unexpected release; inspect upstream before patching' >&2; exit 1; }
if [[ -d "$pkg/patches" ]] && grep -R -Fq -- '+  uv_run(server->loop, UV_RUN_DEFAULT);' "$pkg/patches"; then
  echo 'A similar patch already exists; inspect it before proceeding' >&2; exit 1
fi
[[ ! -e "$pf" ]] || { echo 'Patch filename already exists; refusing overwrite' >&2; exit 1; }
mkdir -p "$pkg/patches"
cat > "$pf" <<'PATCH'
Subject: Run ttyd's libuv loop directly for libwebsockets 5.1

Fixes: https://github.com/openwrt/packages/issues/31418
Upstream: https://github.com/tsl0922/ttyd/pull/1589
OpenWrt packaging: https://github.com/openwrt/packages/pull/31426

--- a/src/server.c
+++ b/src/server.c
@@ -610,7 +610,7 @@ int main(int argc, char **argv) {
     uv_signal_start(&signals[i], signal_cb, sig_nums[i]);
   }
 
-  lws_service(context, 0);
+  uv_run(server->loop, UV_RUN_DEFAULT);
 
   for (int i = 0; i < sig_count; i++) {
     uv_signal_stop(&signals[i]);
PATCH
sed -i 's/^PKG_RELEASE:=1$/PKG_RELEASE:=2/' "$mf"
echo 'ttyd 1.7.7-r2 compatibility patch installed'
