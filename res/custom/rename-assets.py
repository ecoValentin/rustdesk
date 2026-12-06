#!/usr/bin/env python3
"""Give the release assets of the custom build uniform names.

  upstream: rustdesk-1.5.4-x86_64.exe, rustdesk-1.5.4-0.x86_64.rpm, rustdesk-1.5.4-aarch64.dmg, ...
  ours:     rustdesk-eco-it-1.5.4-windows-x64.exe, rustdesk-eco-it-1.5.4-linux-x64.rpm, ...

Usage: GH_TOKEN=... GITHUB_REPOSITORY=owner/repo python3 rename-assets.py <tag>
Renames in place through the GitHub API (no download). An asset that already has the target
name (from an earlier run) is deleted first. Unknown assets are listed and left alone.
"""
import json, os, re, sys, urllib.error, urllib.request

PREFIX = "rustdesk-eco-it"
# (regex on the upstream name with group "v" = version) -> target suffix
RULES = [
    (r"rustdesk-(?P<v>[\d.]+)-x86_64\.exe", "windows-x64.exe"),
    (r"rustdesk-(?P<v>[\d.]+)-x86_64\.msi", "windows-x64.msi"),
    (r"rustdesk-(?P<v>[\d.]+)-aarch64\.exe", "windows-arm64.exe"),
    (r"rustdesk-(?P<v>[\d.]+)-aarch64\.msi", "windows-arm64.msi"),
    (r"rustdesk-(?P<v>[\d.]+)-x86-sciter\.exe", "windows-x86.exe"),
    (r"rustdesk-(?P<v>[\d.]+)-x86_64\.dmg", "macos-x64.dmg"),
    (r"rustdesk-(?P<v>[\d.]+)-aarch64\.dmg", "macos-arm64.dmg"),
    (r"rustdesk-(?P<v>[\d.]+)-x86_64\.deb", "linux-x64.deb"),
    (r"rustdesk-(?P<v>[\d.]+)-aarch64\.deb", "linux-arm64.deb"),
    (r"rustdesk-(?P<v>[\d.]+)-armv7-sciter\.deb", "linux-armv7.deb"),
    (r"rustdesk-(?P<v>[\d.]+)-riscv64\.deb", "linux-riscv64.deb"),
    (r"rustdesk-(?P<v>[\d.]+)-x86_64-sciter\.deb", "linux-x64-sciter.deb"),
    (r"rustdesk-(?P<v>[\d.]+)-0\.x86_64\.rpm", "linux-x64.rpm"),
    (r"rustdesk-(?P<v>[\d.]+)-0\.aarch64\.rpm", "linux-arm64.rpm"),
    (r"rustdesk-(?P<v>[\d.]+)-0\.x86_64-suse\.rpm", "linux-x64-suse.rpm"),
    (r"rustdesk-(?P<v>[\d.]+)-0\.aarch64-suse\.rpm", "linux-arm64-suse.rpm"),
    (r"rustdesk-(?P<v>[\d.]+)-0-x86_64\.pkg\.tar\.zst", "linux-x64.pkg.tar.zst"),
    (r"rustdesk-(?P<v>[\d.]+)-x86_64\.AppImage", "linux-x64.AppImage"),
    (r"rustdesk-(?P<v>[\d.]+)-aarch64\.AppImage", "linux-arm64.AppImage"),
    (r"rustdesk-(?P<v>[\d.]+)-x86_64\.flatpak", "linux-x64.flatpak"),
    (r"rustdesk-(?P<v>[\d.]+)-aarch64\.flatpak", "linux-arm64.flatpak"),
    (r"rustdesk-(?P<v>[\d.]+)-x86_64-sciter\.flatpak", "linux-x64-sciter.flatpak"),
    (r"rustdesk-(?P<v>[\d.]+)-universal\.apk", "android-universal.apk"),
    (r"rustdesk-(?P<v>[\d.]+)-aarch64\.apk", "android-arm64.apk"),
    (r"rustdesk-(?P<v>[\d.]+)-armv7\.apk", "android-armv7.apk"),
    (r"rustdesk-(?P<v>[\d.]+)-x86_64\.apk", "android-x64.apk"),
]

API = "https://api.github.com"


def call(method, url, body=None):
    req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body else None, headers={
        "Authorization": "Bearer " + os.environ["GH_TOKEN"],
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    })
    with urllib.request.urlopen(req) as res:
        data = res.read()
        return json.loads(data) if data else None


def main():
    tag = sys.argv[1]
    repo = os.environ["GITHUB_REPOSITORY"]
    rel = call("GET", f"{API}/repos/{repo}/releases/tags/{tag}")
    assets = []
    page = 1
    while True:
        batch = call("GET", f"{API}/repos/{repo}/releases/{rel['id']}/assets?per_page=100&page={page}")
        assets += batch
        if len(batch) < 100:
            break
        page += 1
    by_name = {a["name"]: a for a in assets}
    renamed = 0
    for a in assets:
        for pattern, suffix in RULES:
            m = re.fullmatch(pattern, a["name"])
            if not m:
                continue
            target = f"{PREFIX}-{m['v']}-{suffix}"
            old = by_name.get(target)
            try:
                if old and old["id"] != a["id"]:
                    call("DELETE", f"{API}/repos/{repo}/releases/assets/{old['id']}")
                call("PATCH", f"{API}/repos/{repo}/releases/assets/{a['id']}", {"name": target})
            except urllib.error.HTTPError as exc:
                if exc.code != 404:
                    raise
                print(f"skipped {a['name']}: changed meanwhile (404)")
                break
            print(f"{a['name']} -> {target}")
            renamed += 1
            break
        else:
            if not a["name"].startswith(PREFIX):
                print(f"left as is: {a['name']}")
    print(f"{renamed} assets renamed")


if __name__ == "__main__":
    main()
