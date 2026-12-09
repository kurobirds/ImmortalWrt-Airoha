#!/usr/bin/env python3
"""Let users explicitly trust a locally uploaded APK in LuCI "Software".

Problem: LuCI's package-manager page uploads to /tmp/upload.apk and runs
`apk add /tmp/upload.apk`. apk rejects it ("UNTRUSTED signature") because
locally built packages are not signed with a key in /etc/apk/keys.

A silent backend bypass (always adding --allow-untrusted) removes the user's
decision. This patch instead:

  1. adds an unchecked-by-default checkbox to the upload confirmation dialog
     ("I trust this package ... --allow-untrusted"), and
  2. makes /usr/libexec/package-manager-call honour --allow-untrusted ONLY for
     `apk add /tmp/upload.apk` (exactly one package, exactly that path).
     Everywhere else the flag is ignored, so the ACL wildcard
     `package-manager-call install *` cannot be used to install arbitrary
     unsigned packages or URLs.

Run from the ImmortalWrt source root after `feeds install`. Idempotent; aborts
(without touching either file) if upstream changed and the anchors no longer
match, so a half-applied patch is impossible.
"""
from __future__ import annotations

import sys
from pathlib import Path

PKG = Path("feeds/luci/applications/luci-app-package-manager")
SCRIPT = PKG / "root/usr/libexec/package-manager-call"
VIEW = PKG / "htdocs/luci-static/resources/view/package-manager.js"

SCRIPT_MARK = "# Local APK upload trust"
VIEW_MARK = "allow-untrusted-cb"

# --- package-manager-call -------------------------------------------------
# apk/opkg option loops drop unknown "-*" flags, so remember the flag first.
S_ANCHOR_1 = "action=$1\nshift\n"
S_ADD_1 = (
    "action=$1\nshift\n\n"
    f"{SCRIPT_MARK} (explicit opt-in from the LuCI upload dialog)\n"
    "allow_untrusted=0\n"
    "for _arg in \"$@\"; do\n"
    "\t[ \"$_arg\" = \"--allow-untrusted\" ] && allow_untrusted=1\n"
    "done\n"
)
S_ANCHOR_2 = "\t\t\tif flock -x 200; then\n"
S_ADD_2 = (
    f"\t\t\t{SCRIPT_MARK}: only `apk add /tmp/upload.apk`, nothing else\n"
    "\t\t\tif [ \"$allow_untrusted\" = \"1\" ] && [ \"$ipkg_bin\" = \"apk\" ] \\\n"
    "\t\t\t   && [ \"$action\" = \"add\" ] && [ \"$#\" -eq 1 ] \\\n"
    "\t\t\t   && [ \"$1\" = \"/tmp/upload.apk\" ]; then\n"
    "\t\t\t\tcmd=\"$cmd --allow-untrusted\"\n"
    "\t\t\tfi\n\n"
)

# --- package-manager.js ---------------------------------------------------
V_ANCHOR_DLG = (
    "\t\t\t\tres.sha256sum ? E('li', {}, '%s: %s'.format(_('SHA256'), res.sha256sum)) : ''\n"
    "\t\t\t]),\n"
)
V_ADD_DLG = V_ANCHOR_DLG + (
    "\t\t\tL.hasSystemFeature('apk') ? E('p', {}, [\n"
    "\t\t\t\tE('label', { 'class': 'cbi-checkbox' }, [\n"
    f"\t\t\t\t\tE('input', {{ 'id': '{VIEW_MARK}', 'type': 'checkbox', 'name': 'allow-untrusted' }}), ' ',\n"
    f"\t\t\t\t\tE('label', {{ 'for': '{VIEW_MARK}' }}), ' ',\n"
    "\t\t\t\t\t_('I trust this package and allow installing it even though its signature cannot be verified (--allow-untrusted)')\n"
    "\t\t\t\t])\n"
    "\t\t\t]) : '',\n"
)
# The checkbox must be read before ui.showModal() replaces the dialog.
V_ANCHOR_READ = "\t\tconst i18n = document.querySelector('input[name=\"i18ninstall\"]');\n"
V_ADD_READ = V_ANCHOR_READ + "\t\tconst aut = document.querySelector('input[name=\"allow-untrusted\"]');\n"
V_ANCHOR_ARGV = "\t\tif (owr && owr.checked)\n\t\t\targv.push('--force-overwrite');\n"
V_ADD_ARGV = V_ANCHOR_ARGV + "\n\t\tif (aut && aut.checked)\n\t\t\targv.push('--allow-untrusted');\n"


def patch(path: Path, mark: str, steps: list[tuple[str, str]]) -> str | None:
    """Return patched text, or None if already patched. Exit on anchor mismatch."""
    if not path.is_file():
        sys.exit(f"error: {path} not found (run from source root after feeds install)")
    text = path.read_bytes().decode("utf-8")
    if "\r" in text:
        sys.exit(f"error: {path} has CRLF line endings, refusing to patch")
    if mark in text:
        return None
    for old, new in steps:
        if text.count(old) != 1:
            sys.exit(f"error: unsupported upstream {path.name}: anchor found {text.count(old)}x, expected 1:\n{old}")
        text = text.replace(old, new)
    return text


def main() -> None:
    new_script = patch(SCRIPT, SCRIPT_MARK, [(S_ANCHOR_1, S_ADD_1), (S_ANCHOR_2, S_ADD_2 + S_ANCHOR_2)])
    new_view = patch(VIEW, VIEW_MARK, [(V_ANCHOR_DLG, V_ADD_DLG), (V_ANCHOR_READ, V_ADD_READ), (V_ANCHOR_ARGV, V_ADD_ARGV)])
    if new_script is None and new_view is None:
        print("package-manager upload trust patch already present")
        return
    # Both computed successfully -> write (atomic w.r.t. anchor failures).
    for path, text in ((SCRIPT, new_script), (VIEW, new_view)):
        if text is not None:
            path.write_bytes(text.encode("utf-8"))
            print(f"patched {path}")


if __name__ == "__main__":
    main()
