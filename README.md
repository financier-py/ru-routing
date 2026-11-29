# ru-routing

ru-routing is a set of domain and IP lists for split tunneling from Russia: what
doesn't open without a VPN, and what is better kept outside of it. A category
says what is in it (`youtube`, `ru-blocked`, `ip-check`), not where to send it.
That part is up to your config.

The lists are rebuilt every night. When something changes, a new
[release](../../releases/latest) comes out with a short list of what changed.

## Download

| | lite | standard | full | max |
|---|---|---|---|---|
| Xray, v2ray (Happ, INCY, v2rayN) | [geosite][s-lite] · [geoip][i-lite] | [geosite][s-std] · [geoip][i-std] | [geosite][s-full] · [geoip][i-full] | [geosite][s-max] · [geoip][i-max] |
| Mihomo (Clash Meta, FlClash, Koala, RabbitHole) | [rule-sets][m-lite] | [rule-sets][m-std] | [rule-sets][m-full] | [rule-sets][m-max] |
| Plain text | [lists][t-lite] | [lists][t-std] | [lists][t-full] | [lists][t-max] |

[s-lite]: ../../releases/latest/download/geosite-lite.dat
[i-lite]: ../../releases/latest/download/geoip-lite.dat
[s-std]: ../../releases/latest/download/geosite-standard.dat
[i-std]: ../../releases/latest/download/geoip-standard.dat
[s-full]: ../../releases/latest/download/geosite-full.dat
[i-full]: ../../releases/latest/download/geoip-full.dat
[s-max]: ../../releases/latest/download/geosite-max.dat
[i-max]: ../../releases/latest/download/geoip-max.dat
[m-lite]: ../../releases/latest/download/mihomo-lite.tar.gz
[m-std]: ../../releases/latest/download/mihomo-standard.tar.gz
[m-full]: ../../releases/latest/download/mihomo-full.tar.gz
[m-max]: ../../releases/latest/download/mihomo-max.tar.gz
[t-lite]: ../../releases/latest/download/text-lite.tar.gz
[t-std]: ../../releases/latest/download/text-standard.tar.gz
[t-full]: ../../releases/latest/download/text-full.tar.gz
[t-max]: ../../releases/latest/download/text-max.tar.gz

## Usage

Xray looks for `geosite.dat` and `geoip.dat` next to its binary or in
`XRAY_LOCATION_ASSET`. The rules that matter:

```json
{"domain": ["geosite:ip-check", "geosite:push", "geosite:os-updates"], "outboundTag": "direct"},
{"domain": ["geosite:ru-unreachable"], "outboundTag": "proxy"},
{"ip": ["geoip:ru-unreachable"], "outboundTag": "proxy"},
{"network": "tcp,udp", "outboundTag": "direct"}
```

In Mihomo every category is its own rule provider. Point it at the file on the
`release` branch; the jsDelivr link is the same file, for networks where
raw.githubusercontent.com is slow or blocked:

```
https://raw.githubusercontent.com/financier-py/ru-routing/release/full/mihomo/geosite/ru-unreachable.mrs
https://cdn.jsdelivr.net/gh/financier-py/ru-routing@release/full/mihomo/geosite/ru-unreachable.mrs
```

Full configs are in [`examples/`](examples), for Xray and Mihomo. `smart` sends
only what doesn't open from Russia through the tunnel, `classic` sends
everything except Russian sites.

## Categories

<!-- categories -->
| Category | Contents |
|---|---|
| **What doesn't open from Russia** | |
| `ru-unreachable` | Everything known not to open from Russia without a tunnel: blocked, geoblocked or throttled |
| `ru-blocked` | Blocked by Roskomnadzor |
| `geoblock-ru` | Services that refuse Russian users on their own |
| `hand-checked` | Hosts checked by hand from a Russian home connection, broken at home and fine abroad |
| **Found by the scanner** | |
| `scan-broken` | Sites that don't open from a Russian home connection but do from abroad: blocked, throttled or geoblocked, in every home scan |
| `scan-working` | Sites on block lists that open fine from a Russian home connection, in every home scan |
| `scan-throttled` | Hosting networks where pages freeze after the first 15 KB or so from a Russian home connection, while abroad they load in full |
| **Services** | |
| `ai` | AI services: ChatGPT, Claude, Gemini, Copilot, Perplexity and others |
| `discord` | Discord: apps, web, media and voice |
| `google` | Every Google service |
| `hdrezka` | HDRezka and its mirrors |
| `hypixel` | Hypixel, the Minecraft server |
| `meta` | Meta: Facebook, Instagram, WhatsApp, Threads |
| `roblox` | Roblox: site, launcher and game servers |
| `telegram` | Telegram: apps, web and the networks of its data centers |
| `tiktok` | TikTok |
| `twitter` | X, formerly Twitter |
| `youtube` | YouTube: site, apps, player and video CDN |
| `torrent` | Public BitTorrent trackers |
| **Keep outside the tunnel** | |
| `ru` | Russian sites and networks |
| `ip-check` | Services that show your IP address and where it is |
| `push` | Push notifications from Apple and Google |
| `os-updates` | Updates and downloads of Windows, Android, Chrome and Apple systems |
| **Ads and telemetry** | |
| `ads` | Ads and trackers |
| `ads-big` | Ads and trackers, the aggressive list |
| `win-spy` | Windows telemetry |
| **Hosting and CDN networks, by address** | `akamai`, `amazon`, `cdn77`, `cloudflare`, `cloudfront`, `contabo`, `digitalocean`, `hetzner`, `linode`, `m247`, `oracle`, `ovh`, `scaleway`, `vultr` |
<!-- /categories -->

Put `ip-check`, `push` and `os-updates` above `ru-unreachable`: some Google
services refuse Russia, so `ru-unreachable` has all of `google.com`, push
notifications included.

## Variants

The Roskomnadzor registry has over 1.6 million domains. I checked a sample of
the ones nobody visits: two thirds don't exist anymore, the rest are mostly
casino and pirate cinema clones. They still cost memory, and a VPN extension on
iOS gets 50 MB.

So there are four variants with the same categories. They differ in how much of
the bulk lists they keep, most visited in Russia first, by the
[Chrome UX Report](https://github.com/zakird/crux-top-lists).

| Variant | For | Memory at startup |
|---|---|---|
| `lite` | iOS, if `standard` doesn't fit | same as `standard` for now |
| `standard` | iOS and other phones | lists about 13 MiB; the whole core about 17 MiB in Xray, 25 MiB in Mihomo |
| `full` | Android, desktops, routers | not measured |
| `max` | routers with memory to spare | lists over 150 MiB |

`lite` and `standard` skip the big ad list. Today the popular part of the
registry fits into all three limits, so `lite`, `standard` and `full` have the
same `ru-unreachable`. Every release measures the memory again, the numbers are
in its notes. Limits are in [`variants.toml`](variants.toml).

## Where the lists come from

Public lists first: the registry, v2fly, itdog, antifilter, re:filter,
no-russia-hosts, OISD and others, see [`sources.toml`](sources.toml). If a
source is down or suddenly shrinks, the build uses its last good copy.

On top of that, a scanner opens the sites people in Russia visit, from home
connections in Russia and from abroad, and compares the two. The status code
alone isn't enough (block pages often return 200), so it looks at what came back:

- **blocked**: the connection is reset, or a block page comes back;
- **throttled**: the page freezes after about 16 KB;
- **geoblocked**: the page says it isn't available in your country, or the
  service returns 403 while abroad it works.

Scripts and styles a page loads from other hosts are checked too, since a page
can load while its CDN is throttled. A site goes into `scan-broken` only if it
failed in every home scan and loaded abroad. Scan results are in
[`data/scan/`](data/scan).

`python -m ru_routing browse` opens sites in a real browser (needs Playwright)
and records every host a page requests, which finds APIs and CDNs the plain
scanner doesn't see. `tools/hostings.py` samples sites by hosting network;
the /24s where pages freeze go to `scan-throttled`.

## Help with a scan

Blocking differs between providers, so every home connection helps. You need
Python 3.11 or newer and nothing else.

```
git clone --depth 1 https://github.com/financier-py/ru-routing
cd ru-routing
curl -LO https://github.com/financier-py/ru-routing/releases/latest/download/targets.txt
python -m ru_routing scan targets.txt --limit 100000
```

100 000 sites take an hour or two. The most visited ones go first, so stopping
early is fine, and a stopped scan continues where it left off. If a VPN is on,
the scanner goes around it through your home connection, or asks you to turn it
off. The result is `scan.jsonl`, with which sites opened and how, and nothing
about you or your computer. Attach it to an issue.

On Windows, install Python from [python.org](https://www.python.org/downloads/)
and run the same commands in PowerShell.

## Building

```
python -m ru_routing build          # every variant into dist/
python -m ru_routing check          # checks.txt against the build
python -m ru_routing why chatgpt.com
```

```
$ python -m ru_routing why chatgpt.com
ai: domain:chatgpt.com  (v2fly/openai:3)
ru-blocked: domain:chatgpt.com  (runetfreedom/ru-blocked)
```

Mihomo rule-sets need [mihomo](https://github.com/MetaCubeX/mihomo) in `PATH`
or in `$MIHOMO`. `python -m tools.memory` measures what a variant costs a core;
build Xray with the phone matcher first (`tools/build-xray.sh`).

A category is a file in [`data/`](data), in the
[v2fly/domain-list-community](https://github.com/v2fly/domain-list-community)
format with a few additions:

```
# The first comment block describes the category.

example.com                  the domain and all its subdomains
full:www.example.com         this exact name only
keyword:example              substring
regexp:^ex(am)?ple\.         regular expression
ip:91.108.4.0/22             network
asn:62041                    every network of an autonomous system
resolve:mc.hypixel.net       the addresses this name has at build time
include:youtube              another category
include:v2fly/google @ads    an upstream list, entries marked @ads only
exclude:ip-check             drop whatever another category has
```

## License

The code is MIT ([LICENSE](LICENSE)). The lists include GPL-3.0 data, so the
lists are GPL-3.0 ([LICENSE-LISTS](LICENSE-LISTS)).
