# 第三方供应商插件：providers-hub（一包多渠道）

## When to use

适用问题："某个渠道为什么登录了还显示未配置 / 读不到额度"、"这个选项在哪配"、
"怎么给这个渠道换模型/开关"。源码在本机可直接读，不必反编译 magpie 主程序。

## 形态与命名

- 包名 `magpie-providers-hub`（第三方 Magpie 适配版，源 `Gyl1219/magpie-providers-hub`，
  上游是 `iJetLi/dsh-providers-hub`）。**一个包注册十几条供应商**，id 都带 `hub-` 前缀：
  `hub-astudio`、`hub-accio`、`hub-lobsterai`、`hub-magicrew(-intl)`、`hub-autoclaw(-cn)`、
  `hub-loomy`、`hub-monkeycode(-intl)`、`hub-qiniu`、`hub-today(-intl)`。
- 模型 id = `hub-<渠道>/<模型>`（目录里插件返回裸模型名，magpie 补供应商前缀）。
- 拆成"一渠道一供应商"的原因：magpie 的故障转移与开关都是 provider 粒度，聚合在一条下面
  会一荣俱荣一损俱损。
- 本机已装版本读 `plugins/node_modules/magpie-providers-hub/package.json`；`plugins.json`
  只有 spec（可带 `options`）。

## 装 / 改 / 重载

```bash
M=/mnt/c/Users/1data/AppData/Local/Programs/magpie/magpie.exe
"$M" plugin add github:Gyl1219/magpie-providers-hub     # 或 npm 包名
"$M" plugin login hub-qiniu                            # 按 provider id 登录，各登各的
"$M" plugin off magpie-providers-hub && "$M" plugin on magpie-providers-hub
```

终端每次按文件夹当前内容加载；应用里必须关掉再打开。改代码/改 options 后不重载 = 仍读旧值。

## 额度卡为什么"读不到"

1. 插件把**额度查询当成能力而不是前提**：查不到就只输出一句说明，不报错、不画百分比
   （画满条＝编数据，magpie 会据此误挂账号）。
2. 有些渠道上游**根本没有"剩余额度"接口**（七牛只给已用量）。认为"没额度就是坏了"是误判。
3. 可选凭据（AK/SK、控制台 cookie）走**插件 options**，不走登录问项 —— 设计上刻意如此：
   早前做成登录问项时真机被填成同一个 key，卡片出现假的"剩余 100%"。

排查顺序：读卡片原文拿 option 键名 → `grep -n 'options\.' src/<渠道>.mjs` 看消费点 →
`magpie plugin options <包名>` 看现值 → 写值 → 重载 → 回卡片核对。

## 七牛云（hub-qiniu）

- **两套凭据，绝不混用**：控制台 API Key（`sk-`，Bearer）只调模型；AccessKey/SecretKey
  （各约 40 位，不带 `sk-`）只做签名读用量。AK/SK 权限极高，插件只把它送给用量接口。
- 端点：模型 `https://api.qnaigc.com/v1`（OpenAI 兼容），目录 `{base}/models` 可匿名读；
  用量 `GET https://api.qiniu.com/ai/inapi/v3/stat/new`（AK/SK 签名，按自然日、北京时间 0 点重置）。
- options 键：`qiniuAccessKey`、`qiniuSecretKey`（配了才查用量）；`qiniuDailyQuota`（手填每日
  token 上限，有了才画剩余百分比）、`qiniuUsageModel`（默认只统计 `-free` 模型）、
  `qiniuActivityTier`（`verified` / `verified-plus`，档位截止日写在 src 的 `ACTIVITY_ENDS_AT`，
  过期后自动退回"只报已用"——先读常量再建议用户填）。
- 填错自检：值以 `sk-` 开头 → 被判成"填成了 API Key"；用量接口 401/403 → 密钥错或不同账号。
- 模型 id 带斜杠（`deepseek/deepseek-v4-pro`），聚合层只取最后一段 ⇒ 插件目录用去前缀短名，
  `chat` 再还原完整 id。手填模型名必须与模型广场逐字一致。

## 讯飞 Loomy（hub-loomy）：双积分池与"永久积分没被用"的真因

- 上游 `https://loomyad.xunfei.cn/api/v1`。两个凭据头：`chat/completions` 认
  `Authorization: Bearer…`，余额/签到只认**小写 `token` 头**；业务失败恒 HTTP 200，成败读 body `code`
  （`000000`=OK，`100002`=登录失效，不重试、提示重登）。无 refresh 端点，14 天重登。
- **两个积分池**：`GET /points/records?pageNo=&pageSize=&recordType=all` 返回 `balance`（永久积分）、
  `dailyBalance`（每日赠送），`list[]` 每条含 `consumeSource`（`daily` / `permanent`）与
  `pointsActual`；`POST /points/first-login` 发每日额度（`alreadyProcessed` 判幂等；
  **`dailyQuota` 只在这里返回，别硬编码 5000**）。直接带 `token` 打这个只读端点，就能看
  "每日池真的用完了吗、之后到底在扣哪个池"——不受 magpie 黑盒影响。
- **上游服务端在每日池见底后会自动继续扣永久积分且不报错**（静默降级，`consumeSource` 从
  `daily` 翻成 `permanent`）：所以"永久积分用不出去"**几乎总是 magpie 侧把账号判为已用尽**，
  不是上游或插件 chat 拒绝。插件 `chat()` 只做 OpenAI 兼容直传，本身不选池。
- 插件 `usage()`（`src/loomy.mjs`）上报两个窗口：`永久积分`(amount/limit 形态、`used` 恒 0)、
  `每日赠送`(百分比窗、span 86400、北京午夜 resetsAt)。**两个窗口都没 `aside`** ⇒ 每日池一到 100%
  就把整号冷藏到北京午夜（路由日志表现为 `usedWindow:"每日赠送"`、`due:<北京次日 00:00Z>`），
  期间的请求全转走，永久积分自然"用不出去"。修法：给 `每日赠送` 加 `aside: true`，并保证
  两池都空时仍有耗尽信号（`永久积分` 恒 `used:0` 本身不报警）。
- AGENTS.md 定案的 `expiryBandedWindows`/`aside` 折叠约定只适用于**到期包型**渠道；loomy 属于
  "余额/重置型"（永久余额 + 每日重置窗），不要硬套滚动指针。

## 其它渠道的共性坑

- **签到制渠道要开 magpie 的自动签到**（`pluginCheckins` 默认关，设置 → 插件 → 本渠道）。
  不开的典型现象：登录成功、模型列表有，一调用就 402 / 积分恒 0。qiniu 不签到（`checkin` inactive）。
- `refresh()` 直接抛错的渠道 = 上游无续期端点（qiniu / today / loomy / monkeycode 等），
  过期只能重登，不要试图"修续期"。
- 同一插件的 options 是**插件级共享**，13 条渠道共用一个对象；写之前读现值再合并。
- AK/SK 等凭据以明文存在 `plugins.json` 的 `options` 里，交付时说明这一点（用户自行决定是否落盘）。
