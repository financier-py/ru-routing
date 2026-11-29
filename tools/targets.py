"""Make targets.txt for volunteer scans, most visited first.

    python -m tools.targets dist/lite > targets.txt

Includes everything in ru-unreachable (to find what actually works) and
foreign sites popular in Russia that aren't listed (to find what's broken),
sorted by CrUX rank, with probes.txt first. Listed domains are checked via
their most visited host, e.g. www.example.com rather than example.com.
"""

import sys
from pathlib import Path

from ru_routing import sources
from ru_routing.rules import suffixes
from ru_routing.variants import UNRANKED

SKIP = ("ru", "su", "xn--p1ai", "ua")  # .ua is tunneled as a whole


def main():
    variant = Path(sys.argv[1] if len(sys.argv) > 1 else "dist/lite")
    listed = set()
    for line in (variant / "text" / "geosite" / "ru-unreachable.txt").read_text().splitlines():
        kind, _, value = line.partition(":")
        if kind in ("domain", "full"):
            listed.add(value)

    cache = sources.Cache(sources.load_config("sources.toml"), ".cache", offline=True)
    best, russian = {}, {}
    for host, rank in cache.ranks():
        best[host] = min(rank, best.get(host, UNRANKED))
    for host, rank in cache.ranks(countries=["ru"]):
        russian[host] = min(rank, russian.get(host, UNRANKED))

    picked = {}  # host -> rank
    covered = set()
    for host, rank in best.items():
        if host.rsplit(".", 1)[-1] in SKIP:
            continue
        owner = next((s for s in suffixes(host) if s in listed), None)
        if owner:
            covered.add(owner)
            picked[host] = rank
        elif host in russian:
            picked[host] = russian[host]
    for domain in listed - covered:
        if domain.rsplit(".", 1)[-1] not in SKIP:
            picked.setdefault(domain, UNRANKED)

    for line in Path("probes.txt").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            print(0, line.strip())
    for host, rank in sorted(picked.items(), key=lambda x: (x[1], x[0])):
        print(rank if rank < UNRANKED else "-", host)


if __name__ == "__main__":
    main()
