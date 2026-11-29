"""Build the target list for a sweep.

    python -m tools.sweep_targets dist/full > world.txt
    python -m ru_routing sweep add world.txt --source world

Priority order: probes.txt, CrUX for Russia, other CrUX countries, then the
Tranco, Cisco Umbrella and Majestic top 1M. Umbrella is DNS-based, so it has
the API and CDN hosts that web rankings miss.

Skips .ru/.su/.рф, .ua (tunneled as a whole) and anything in ru-unreachable.
"""

import io
import sys
import zipfile
from pathlib import Path

from ru_routing import sources
from ru_routing.rules import suffixes

LISTS = [
    ("tranco", "https://tranco-list.eu/top-1m.csv.zip", 1),
    ("umbrella", "https://s3-us-west-1.amazonaws.com/umbrella-static/top-1m.csv.zip", 1),
    ("majestic", "https://downloads.majestic.com/majestic_million.csv", 2),
]
SKIP_ZONES = ("ru", "su", "xn--p1ai", "ua")
TIER = 10_000_000  # priority band per source


def top_list(name, url, column, cache=Path(".cache/world")):
    path = cache / name
    if not path.exists():
        cache.mkdir(parents=True, exist_ok=True)
        data = sources.download(url)
        if url.endswith(".zip"):
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                data = z.read(z.namelist()[0])
        path.write_bytes(data)
    for rank, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        fields = line.split(",")
        if len(fields) > column and "." in fields[column]:
            yield fields[column].strip().lower(), rank


def main():
    variant = Path(sys.argv[1] if len(sys.argv) > 1 else "dist/full")
    listed = {line.partition(":")[2] for line in
              (variant / "text" / "geosite" / "ru-unreachable.txt").read_text(encoding="utf-8").splitlines()
              if line.startswith(("domain:", "full:"))}

    def wanted(host):
        return host.rsplit(".", 1)[-1] not in SKIP_ZONES and not any(s in listed for s in suffixes(host))

    cache = sources.Cache(sources.load_config("sources.toml"), ".cache", offline=True)
    queue = {}

    def put(host, priority):
        if host not in queue and wanted(host):
            queue[host] = priority

    for line in Path("probes.txt").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            queue[line.strip()] = 0
    for host, rank in cache.ranks(countries=["ru"]):
        put(host, TIER + rank)
    for host, rank in cache.ranks():
        put(host, 2 * TIER + rank)
    for tier, (name, url, column) in enumerate(LISTS, 3):
        for host, rank in top_list(name, url, column):
            put(host, tier * TIER + rank)
    for host, priority in sorted(queue.items(), key=lambda x: x[1]):
        print(priority, host)
    print(f"{len(queue)} targets", file=sys.stderr)


if __name__ == "__main__":
    main()
