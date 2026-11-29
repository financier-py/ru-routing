"""Release notes: what changed since the last release, and how big each list is.

    python -m tools.notes dist --previous last/full --memory memory.txt > notes.md
"""

import argparse
from pathlib import Path


def lines(path):
    return set(path.read_text(encoding="utf-8").split()) if path.exists() else set()


def sizes(variant):
    """category -> (domains, networks)"""
    out = {}
    for kind, column in (("geosite", 0), ("geoip", 1)):
        for path in (variant / "text" / kind).glob("*.txt"):
            counts = out.setdefault(path.stem, [0, 0])
            counts[column] = len(lines(path))
    return out


def cell(counts):
    if not counts:
        return "-"
    domains, networks = counts
    if not domains:
        return f"{networks:,} ip"
    return f"{domains:,}" + (f" + {networks:,} ip" if networks else "")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("dist")
    parser.add_argument("--previous", help="the full variant of the last release, unpacked")
    parser.add_argument("--memory", help="output of tools/memory.py")
    args = parser.parse_args()
    dist = Path(args.dist)
    variants = [v for v in ("lite", "standard", "full", "max") if (dist / v).is_dir()]

    if args.previous and Path(args.previous).is_dir():
        changed = []
        for kind in ("geosite", "geoip"):
            names = {p.name for p in (dist / "full" / "text" / kind).glob("*.txt")}
            names |= {p.name for p in (Path(args.previous) / "text" / kind).glob("*.txt")}
            for name in sorted(names):
                old = lines(Path(args.previous) / "text" / kind / name)
                new = lines(dist / "full" / "text" / kind / name)
                if old != new:
                    changed.append(f"| `{Path(name).stem}` {'ip' if kind == 'geoip' else ''} "
                                   f"| +{len(new - old):,} | -{len(old - new):,} |")
        print("Changes in `full` since the last release:\n")
        if changed:
            print("| Category | Added | Removed |\n|---|---:|---:|")
            print("\n".join(changed))
        else:
            print("the lists are the same, only targets.txt changed.")
        print()

    table = {v: sizes(dist / v) for v in variants}
    print("| Category | " + " | ".join(variants) + " |")
    print("|---|" + "---:|" * len(variants))
    for name in sorted(set().union(*table.values())):
        print(f"| `{name}` | " + " | ".join(cell(table[v].get(name)) for v in variants) + " |")

    if args.memory and Path(args.memory).exists():
        print("\nMemory in Xray and Mihomo on Linux, mobile settings:\n")
        print("```\n" + Path(args.memory).read_text(encoding="utf-8").rstrip() + "\n```")


if __name__ == "__main__":
    main()
