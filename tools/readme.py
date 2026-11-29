"""Rewrite the category table in README.md from the descriptions in data/.

    python -m tools.readme
"""

from pathlib import Path

from ru_routing import rules

GROUPS = [
    ("What doesn't open from Russia", ["ru-unreachable", "ru-blocked", "geoblock-ru", "hand-checked"]),
    ("Found by the scanner", ["scan-broken", "scan-working", "scan-throttled"]),
    ("Services", ["ai", "discord", "google", "hdrezka", "hypixel", "meta", "roblox", "telegram", "tiktok",
                  "twitter", "youtube", "torrent"]),
    ("Keep outside the tunnel", ["ru", "ip-check", "push", "os-updates"]),
    ("Ads and telemetry", ["ads", "ads-big", "win-spy"]),
]
HOSTINGS = "Hosting and CDN networks, by address"


def main():
    categories = rules.load_dir("data")
    placed = {name for _, names in GROUPS for name in names}
    hostings = sorted(n for n in categories if n not in placed)
    rows = []
    for title, names in GROUPS:
        rows.append(f"| **{title}** | |")
        for name in names:
            first = categories[name].description.split(". ")[0].rstrip(".")
            rows.append(f"| `{name}` | {first} |")
    rows.append(f"| **{HOSTINGS}** | " + ", ".join(f"`{n}`" for n in hostings) + " |")
    table = "| Category | Contents |\n|---|---|\n" + "\n".join(rows) + "\n"
    path = Path("README.md")
    text = path.read_text(encoding="utf-8")
    start, end = "<!-- categories -->\n", "<!-- /categories -->"
    head, rest = text.split(start, 1)
    path.write_text(head + start + table + end + rest.split(end, 1)[1], encoding="utf-8")


if __name__ == "__main__":
    main()
