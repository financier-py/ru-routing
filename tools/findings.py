"""Fold home scans into data/scan/scan-broken and data/scan/scan-working.

    python -m tools.findings --home first.jsonl --home second.jsonl --abroad se.jsonl

A host counts only if at least two home scans got an answer and they all
agree: broken there and fine abroad, or working. A scan without an answer,
say a DNS timeout, says nothing either way. Pages and the resources they load
are both looked at.

What is already in the files stays, unless a new scan says otherwise. Then
scan-broken is cleaned: names that a wider rule of ru-unreachable already
covers (all of .ua, a blocked parent domain) and ads go. A broken domain may
have working subdomains in scan-working; a config that wants them direct puts
scan-working first. Without --home it only cleans. Needs a build cache
(python -m ru_routing fetch).
"""

import argparse
from pathlib import Path

from ru_routing import probe, rules, scan, sources, verify
from ru_routing.resolve import Resolver

BROKEN = ("blocked", "throttled", "geoblocked")
RANK = {"blocked": 3, "throttled": 3, "geoblocked": 3, "works": 2, "unknown": 1}

# Hosting and CDN zones shared by unrelated sites: list the host, never the zone.
SHARED = ("cloudfront.net", "amazonaws.com", "azureedge.net", "azurefd.net", "azurewebsites.net", "akamaized.net",
          "akamaihd.net", "edgekey.net", "fastly.net", "fastlylb.net", "googleusercontent.com", "appspot.com",
          "firebaseapp.com", "web.app", "github.io", "githubusercontent.com", "vercel.app", "netlify.app",
          "pages.dev", "workers.dev", "herokuapp.com", "onrender.com", "fly.dev", "b-cdn.net", "r2.dev",
          "cdn77.org", "jsdelivr.net", "blogspot.com", "wordpress.com", "tumblr.com", "substack.com",
          "myshopify.com", "wixsite.com", "webflow.io", "gitbook.io", "notion.site", "readthedocs.io")

HEADER = {
    "scan-broken": """# Sites that don't open from a Russian home connection but do from abroad:
# blocked, throttled or geoblocked, in every home scan. Only what the other
# lists in ru-unreachable don't already cover. Written by tools/findings.py.
""",
    "scan-working": """# Sites on block lists that open fine from a Russian home connection, in every
# home scan. Written by tools/findings.py.
""",
}


def rule(host):
    if any(host == z or host.endswith("." + z) for z in SHARED):
        return f"full:{host}"
    return host.removeprefix("www.")


def name(r):
    return r.removeprefix("full:")


def verdicts(home, abroad):
    """host -> verdict, for pages and the resources they pull in. A host seen both
    as a page and as a URL keeps its worst verdict."""
    out = {}
    pages = {host: scan.verdict(record, abroad.get(host)) for host, record in home.items()}
    resources, _ = scan.resource_verdicts(home, abroad)
    for target, v in [*resources.items(), *pages.items()]:
        host = probe.split_target(target)[0]
        if RANK[v] >= RANK[out.get(host, "unknown")]:
            out[host] = v
    return out


def found(home_paths, abroad_paths, lists):
    abroad = scan.load(*abroad_paths)
    runs = [verdicts(scan.load(path), abroad) for path in home_paths]
    broken, working = set(), set()
    for host in set().union(*runs):
        seen = [r[host] for r in runs if r.get(host, "unknown") != "unknown"]
        if len(seen) < 2:
            continue
        if all(v in BROKEN for v in seen):
            broken.add(rule(host))
        elif all(v == "works" for v in seen) and lists.contains("ru-unreachable", host):
            working.add(rule(host))
    return broken, working


def read(path):
    if not path.exists():
        return set()
    return {line.strip() for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#")}


def covering(data, cache):
    """Domains that ru-unreachable sends through the tunnel in every variant without
    scan-broken, and ads."""
    categories = rules.load_dir(data)
    whole = categories["ru-unreachable"]
    rest = rules.Category("rest", links=[(link, where) for link, where in whole.links
                                         if link.op == "include" and link.target != "scan-broken"])
    resolver = Resolver({**categories, "rest": rest}, cache)
    # bulk lists are cut down in smaller variants, so only curated rules count as cover
    cover = {r.value for r, origin in resolver.resolve("rest").items() if r.kind == "domain" and not origin.bulk}
    ads = {r.value for r in resolver.resolve("ads") if r.kind in ("domain", "full")}
    return cover, ads


def clean(broken, working, cover, ads):
    names = {name(r) for r in broken if not r.startswith("full:")}
    kept = set()
    for r in broken:
        host = name(r)
        parents = list(rules.suffixes(host))[1:]
        if any(s in cover for s in rules.suffixes(host)) or host in ads:
            continue
        if not r.startswith("full:") and any(p in names for p in parents):
            continue  # its parent domain is listed already
        kept.add(r)
    return kept, {r for r in working if r not in kept}


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--home", action="append", default=[])
    parser.add_argument("--abroad", action="append", default=[])
    parser.add_argument("--data", default="data")
    parser.add_argument("--cache", default=".cache")
    parser.add_argument("--lists", default="dist/full", help="a build, to tell which sites are on block lists")
    args = parser.parse_args()
    if len(args.home) == 1 or (args.home and not args.abroad):
        parser.error("give at least two --home scans and one --abroad")

    folder = Path(args.data, "scan")
    broken, working = read(folder / "scan-broken"), read(folder / "scan-working")
    if args.home:
        new_broken, new_working = found(args.home, args.abroad, verify.Lists(args.lists))
        gone_b, gone_w = {name(r) for r in new_working}, {name(r) for r in new_broken}
        broken = {r for r in broken if name(r) not in gone_b} | new_broken
        working = {r for r in working if name(r) not in gone_w} | new_working

    cache = sources.Cache(sources.load_config("sources.toml"), args.cache, offline=True)
    broken, working = clean(broken, working, *covering(args.data, cache))
    for file, found_rules in (("scan-broken", broken), ("scan-working", working)):
        text = HEADER[file] + "\n" + "".join(f"{r}\n" for r in sorted(found_rules))
        (folder / file).write_text(text, encoding="utf-8")
        print(file, len(found_rules))


if __name__ == "__main__":
    main()
