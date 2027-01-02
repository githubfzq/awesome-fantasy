# 国内网络下的链接死活判定表

背景：本机在中国大陆网络，大量境外/翻墙相关域名被 DNS 污染或 SNI 阻断。「打不开」有三种完全不同的原因，处置不同：本地被墙（书签保留）、域名死了（清理）、换域名了（更新书签）。

## 三步判定

1. **本机直连**（只作参考，不代表死活）：
   ```bash
   curl -sSL -o /tmp/b.html -w "%{http_code}|%{url_effective}" --max-time 20 -A "Mozilla/5.0 ..." "$URL"
   ```
   000/超时只说明本地不通。能到 200 时记下最终 URL（301 跳转后的才是当前真入口）。

2. **Cloudflare DoH 判域名死活**（HTTPS 出网，绕过 DNS 污染）：
   ```bash
   curl -s -H 'accept: application/dns-json' "https://cloudflare-dns.com/dns-query?name=HOST&type=A"
   ```
   - `Status: 3`（NXDOMAIN）→ 域名已注销/停用，**真死，清理**。
   - `Status: 2`（SERVFAIL）→ NS 损坏或未正确委派，基本死。
   - 返回 A 记录 → 域名活着，本地只是被污染/被墙；用 `curl --resolve HOST:443:真实IP` 绕过污染实测，能 200 就是活站。

   注意：DoH 有速率限制，**逐条查、失败 sleep 2-3s 再重试**；写成批量循环会整体超时且全军覆没。dns.google 和 quad9 的 DoH 端点在本机网络不通，别浪费时间试。
   另：`dig @8.8.8.8` / `dig @1.1.1.1`（UDP 53）在本机网络同样会拿到污染结果，**不能**用它们判死活——只有 HTTPS DoH（cloudflare-dns.com）可信。

3. **海外出口二次确认**：web_extract 直接抓 URL，抓到内容即活。抓不到不等于死——Cloudflare 挑战页、JS 渲染站、需要登录的面板都抓不到，此时以 DoH 结果为准。

## DNS 污染假 IP 特征

- Facebook/Twitter/Dropbox 段：`157.240.x`、`31.13.x`、`199.59.x`、`162.125.x`、`108.160.x`
- 已知假 IP 池（多个机场域名共用）：`93.46.8.90`、`8.7.198.46`、`59.24.3.174`、`46.82.174.69`
- 典型死域名形态：8.8.8.8 / 1.1.1.1 / 本地 DNS 各返回**不同**的假 IP（Twitter/Facebook 段），而 Cloudflare DoH 说 NXDOMAIN → 域名已删且残留污染，果断清理。

## SNI 阻断 vs IP 错误

`curl --resolve HOST:443:真实IP` 仍 000，多半是 **SNI 阻断**（域名整体在封锁名单），不是 IP 猜错。用另一个域名验证同一 IP 可达性来区分；不要反复换 IP 重试同一个被封锁的 SNI。

## 机场/翻墙类站点找新地址

- **jichangtuijian1.com** 有逐家机场的实测评测：入口可达性逐域名比对、是否跑路、DNS 污染比对、当前可直连入口。搜 `<机场名> jichangtuijian1` 最快拿到「现在该用哪个域名」。同站还有 `pianyijichang`（便宜机场）、`iplc`（专线）等分类页。
- GitHub 上标题写「XX机场官网地址/发布页」的仓库多为第三方批量推广页（同一账号挂几十个仓库），**不能当官网**；仓库 404 也不能说明机场死了——去评测站找官方域名（例：GitHub 仓库死了但机场活着，官方入口已换成新域名）。
- 机场常用「发布页」模式：一个国内可直连的 pages.dev/导航页列出当前全部可用域名。找到发布页（搜索「XX 地址发布页」）比猜面板域名可靠。
