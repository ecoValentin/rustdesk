#!/usr/bin/env python3
"""Bake our own server settings into an upstream RustDesk (AGPL) source tree.

Run from the repository root after `git submodule update --init` (the CI step does this).
Patches libs/hbb_common/src/config.rs:
  * RS_PUB_KEY constant              -> our hbbs public key
  * RENDEZVOUS_SERVERS constant      -> our ID server
  * DEFAULT_SETTINGS / OVERWRITE_SETTINGS -> rendezvous, relay, api, key (+ extra_settings)

Fails loudly when a pattern is not found, so a client can never ship
silently pointing at the public RustDesk servers. Idempotent.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path.cwd()
CONF = Path(__file__).with_name("custom-server.json")
TARGET = ROOT / "libs" / "hbb_common" / "src" / "config.rs"
MARK = "// custom-server: patched"


def rust_str(value: str) -> str:
    return json.dumps(value)  # JSON string escaping is valid for Rust string literals here


def main() -> int:
    cfg = json.loads(CONF.read_text())
    if not TARGET.exists():
        print(f"brand.py: {TARGET} not checked out in this job, nothing to patch")
        return 0
    src = TARGET.read_text()
    if MARK in src:
        print("brand.py: already patched")
        return 0

    host = cfg["rendezvous_server"].strip()
    key = cfg["key"].strip()
    if not host or not key:
        print("brand.py: rendezvous_server and key are required", file=sys.stderr)
        return 1
    settings = {
        "custom-rendezvous-server": host,
        "relay-server": cfg.get("relay_server", "").strip(),
        "api-server": cfg.get("api_server", "").strip(),
        "key": key,
    }
    settings.update({str(k): str(v) for k, v in (cfg.get("extra_settings") or {}).items()})
    settings = {k: v for k, v in settings.items() if v}
    mode = cfg.get("mode", "default")
    if mode not in {"default", "lock"}:
        print("brand.py: mode must be 'default' or 'lock'", file=sys.stderr)
        return 1

    def sub(pattern: str, repl: str, text: str, what: str) -> str:
        new, n = re.subn(pattern, lambda _m: repl, text, count=1, flags=re.M)
        if n != 1:
            print(f"brand.py: pattern for {what} not found in {TARGET}; upstream changed, fix brand.py", file=sys.stderr)
            sys.exit(1)
        return new

    src = sub(r'^pub const RS_PUB_KEY: &str = "[^"]*";',
              f"pub const RS_PUB_KEY: &str = {rust_str(key)};", src, "RS_PUB_KEY")
    src = sub(r'^pub const RENDEZVOUS_SERVERS: &\[&str\] = &\[[^\]]*\];',
              f"pub const RENDEZVOUS_SERVERS: &[&str] = &[{rust_str(host)}];", src, "RENDEZVOUS_SERVERS")

    entries = "".join(f"        m.insert({rust_str(k)}.to_owned(), {rust_str(v)}.to_owned());\n" for k, v in settings.items())
    filled = ("RwLock::new({\n        let mut m = HashMap::new();\n" + entries + "        m\n    });")
    name = "OVERWRITE_SETTINGS" if mode == "lock" else "DEFAULT_SETTINGS"
    pat = re.compile(rf"^(\s*pub static ref {name}: RwLock<HashMap<String, String>> = )Default::default\(\);", re.M)
    src, n = pat.subn(lambda m: m.group(1) + filled, src, count=1)
    if n != 1:
        print(f"brand.py: pattern for {name} not found; upstream changed, fix brand.py", file=sys.stderr)
        return 1

    src = MARK + "\n" + src
    TARGET.write_text(src)
    print(f"brand.py: patched {TARGET} ({mode}): " + ", ".join(f"{k}={v if k != 'key' else v[:8] + '...'}" for k, v in settings.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
