# ru-routing

Списки доменов и IP-адресов для раздельной маршрутизации в России. Идея простая: через VPN идет только то, что без него не открывается, а все остальное _(российские сайты, обновления, пуши)_ идет напрямую.

Списки сделаны в форматах, которые понимают VPN-клиенты: `geosite.dat` и `geoip.dat` для клиентов на Xray _(Happ, INCY, v2rayN и т.д.)_ и `.mrs` для клиентов на Mihomo _(Clash Meta, FlClash, Koala)_. Пересобираются они каждую ночь, и если что-то поменялось, выходит новый [релиз](https://github.com/financier-py/ru-routing/releases/latest).

## Быстрый старт

### 1. Скачать

Списки бывают четырех размеров. Дело в том, что в реестре РКН почти 1,7 млн доменов, и если загрузить их все, VPN-клиент съест много памяти. А на телефоне памяти мало, особенно на iPhone: там VPN-приложению дают всего 50 МБ, и если оно вылезет за них, система его просто закроет. Поэтому из реестра берутся в первую очередь сайты, которые люди реально открывают, и чем меньше вариант, тем меньше таких сайтов в нем:

- `lite` - самый маленький
- `standard` - для телефонов, iPhone в том числе
- `full` - для компьютеров, роутеров и Android, плюс большой список рекламы `ads-big`
- `max` - весь реестр целиком, для роутеров с большим запасом памяти

Если не знаете, что брать, берите `standard`:
- [geosite-standard.dat](https://github.com/financier-py/ru-routing/releases/latest/download/geosite-standard.dat)
- [geoip-standard.dat](https://github.com/financier-py/ru-routing/releases/latest/download/geoip-standard.dat)

Остальные варианты лежат в [релизах](https://github.com/financier-py/ru-routing/releases/latest), там же написано, сколько памяти занимает каждый.

### 2. Подключить в Xray

Xray ищет файлы с именами `geosite.dat` и `geoip.dat` рядом с собой _(или в папке, указанной в переменной `XRAY_LOCATION_ASSET`)_, поэтому скачанные файлы надо туда положить и переименовать. Пример правил:

```json
{
  "routing": {
    "rules": [
      {"domain": ["geosite:ip-check", "geosite:push", "geosite:os-updates"], "outboundTag": "direct"},
      {"domain": ["geosite:ru-unreachable"], "outboundTag": "proxy"},
      {"ip": ["geoip:ru-unreachable"], "outboundTag": "proxy"},
      {"network": "tcp,udp", "outboundTag": "direct"}
    ]
  }
}
```

Правила проверяются сверху вниз, и срабатывает первое подходящее. `ip-check`, `push` и `os-updates` стоят выше `ru-unreachable` специально: часть доменов Google и Apple _(например `googleapis.com`)_ есть и там, и без этого пуши с обновлениями пошли бы через VPN.

### 3. Подключить в Mihomo

```yaml
rule-providers:
  ru-unreachable:
    type: http
    behavior: domain
    format: mrs
    url: https://raw.githubusercontent.com/financier-py/ru-routing/release/standard/mihomo/geosite/ru-unreachable.mrs
    path: ./rules/ru-unreachable.mrs
    interval: 86400

rules:
  - RULE-SET,ru-unreachable,PROXY
  - MATCH,DIRECT
```

Если `raw.githubusercontent.com` не открывается, можно взять тот же файл с jsDelivr: `https://cdn.jsdelivr.net/gh/financier-py/ru-routing@release/standard/mihomo/geosite/ru-unreachable.mrs`

Полные конфиги лежат в [examples/](examples): `smart` _(через VPN только заблокированное)_ и `classic` _(через VPN все, кроме российских сайтов)_.

## Категории

Самая нужная - `ru-unreachable`. Это все, что не открывается из России без VPN, в большинстве случаев хватает только ее. Внутри:
- `ru-blocked` - реестр РКН
- `geoblock-ru` - сервисы, которые сами не пускают пользователей из России _(тот же ChatGPT)_
- списки itdog, antifilter и re:filter
- `scan-broken` - что нашел мой сканер _(про него ниже)_
- `hand-checked` - то, что я проверил руками
- сервисы: `youtube`, `telegram`, `discord`, `meta`, `twitter`, `tiktok`, `ai`, `roblox`, `hypixel`, `hdrezka`

Остальное:
- `ru` - российские сайты и подсети
- `ip-check`, `push`, `os-updates` - то, что лучше пускать напрямую
- `google`, `torrent` - все сервисы Google и публичные торрент-трекеры
- `ads`, `ads-big`, `win-spy` - реклама и телеметрия Windows _(`ads-big` иногда ломает сайты)_
- `scan-working` - сайты из реестра, которые у меня из дома открываются и без VPN
- `scan-throttled` - подсети хостингов, где сайты из России зависают на первых 15 КБ
- сети хостингов по IP: `akamai`, `amazon`, `cdn77`, `cloudflare`, `cloudfront`, `contabo`, `digitalocean`, `hetzner`, `linode`, `m247`, `oracle`, `ovh`, `scaleway`, `vultr`

## Откуда берутся списки

Основа - открытые списки: реестр РКН, v2fly, itdog, antifilter, re:filter, no-russia-hosts и другие _(весь список в [sources.toml](sources.toml))_. Если какой-то источник ночью не ответил, берется его прошлая копия.

Плюс мой сканер. Он открывает популярные сайты сразу из дома в России и из-за границы и сравнивает результат. Если из дома сайт не грузится _(соединение рвется, страница замирает или пишет "недоступно в вашей стране")_, а из-за границы все ок, он попадает в `scan-broken`. Чтобы не ловить случайные сбои, дома каждый сайт проверяется минимум два раза. Все результаты лежат в [data/scan/](data/scan).

## Помочь со сканом

Чем больше разных провайдеров, тем точнее списки, так что если хотите помочь, буду рад :) Нужен только Python 3.11+.

```bash
git clone --depth 1 https://github.com/financier-py/ru-routing
cd ru-routing
curl -LO https://github.com/financier-py/ru-routing/releases/latest/download/targets.txt
python -m ru_routing scan targets.txt --limit 100000
```

Первые 100 тысяч сайтов проверяются час-два. Можно остановить в любой момент, при повторном запуске продолжит с того же места. Если у вас включен VPN, сканер попробует его обойти, а если не выйдет, попросит выключить. В итоге получится `scan.jsonl` _(в нем только сайты и как они открылись, ничего про вас)_, его можно прислать через issue.

## Сборка

```bash
python -m ru_routing build          # собрать все варианты в dist/
python -m ru_routing check          # прогнать проверки из checks.txt
python -m ru_routing why chatgpt.com
```

Для `.mrs` нужен [mihomo](https://github.com/MetaCubeX/mihomo) в `PATH`.

Категории лежат в [data/](data) в формате [v2fly/domain-list-community](https://github.com/v2fly/domain-list-community), плюс несколько своих типов:

```
example.com                  домен со всеми поддоменами
full:www.example.com         только это имя
keyword:example              подстрока
regexp:^ex(am)?ple\.         регулярка
ip:91.108.4.0/22             подсеть
asn:62041                    все подсети автономной системы
resolve:mc.hypixel.net       IP этого имени на момент сборки
include:youtube              другая категория
include:v2fly/google @ads    внешний список, только строки с @ads
exclude:ip-check             убрать то, что есть в другой категории
```

## Лицензия

Код - [MIT](LICENSE), списки - [GPL-3.0](LICENSE-LISTS).
