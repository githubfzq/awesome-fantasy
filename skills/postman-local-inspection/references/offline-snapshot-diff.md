# Postman 离线快照对比与迁移（Windows→Mac 等）

场景：另一台机器（或 Windows 迁移快照）上的 Postman 数据在远程机，要找出本机没有的数据并迁移。同账号机器的云端 collection 集合一致；离线快照的增量价值全在本地层：环境变量值、请求历史/console 时间线、vault secret 引用。

## 拉取快照
- 数据目录常见于 `~/.../roaming/Postman`（Windows 迁移快照在 `<迁移目录>/windows-user/roaming/Postman`）
- 只拉小文件（约 2MB）：`tar czf - storage window Preferences "Local State" Partitions/<uuid>/IndexedDB` over ssh；活跃分区 uuid 取自 `storage/userPartitionData.json` 的 `activePartition`
- SSH 认证挂了先复用存活 mux 连接（见 network-topology 排障套路）

## 对比与提取
- 身份与新旧：userPartitionData.json 的 meta.lastUpdated——快照比本机旧的部分才值得迁
- **环境变量值**：对 IndexedDB leveldb 文件跑 ASCII token 流（正则 `[\x20-\x7e]{2,}` 切片）；变量按 `key" → value"/sessionValue"/completeSessionValue" → 值` 三段式相邻出现：先收集候选变量名（token 精确匹配），再在 value 标记后 2-4 个 token 里抓第一个非关键字的值。不要做整段 leveldb 记录解码——write-batch 边界易错位、V8.deserialize 几乎全部失败，token 流是已验证能出值的路径
- collection 清单差异：对已知名单做 ASCII/UTF-16 字符串计数；名字计数为 0 不代表实体不存在（可能只存 id），要交叉验证
- 历史/console 记录含已解析的真实 URL（如 http://host:port/path），是还原每个接口真实调用姿势的唯一来源

## 回写
- 不要合并 leveldb；在本机 Postman UI 的 Variables 表里填值。回填用 `scripts/fill_env_values.py`（走 CDP，细节见 SKILL.md「写入」一节）
- **回写前先核对两边变量名**：本机变量表可能带后缀（例：`fileForwarderUrlSecure`、`docParserUrlSecure`），快照侧是 `fileForwarderUrl`、`docParserUrl`。按**本机**实际变量名填值，不要按快照名建新行
- secret 型变量（例：`idpStudioAccessKey`、`idpStudioPassword`）在快照里只有 vault 引用、没有明文，填不了——需用户直接给值
- 只有 `ocrUrl`、`idp2BaseUrl` 等少数几个变量在快照里有真实主机值；其余变量的 value 字段是空的，不要把空值当作“该变量已配置”

## 只拿到部分结果时
- 写值脚本逐条回读校验，但**回读只能证明写进了当前激活的那张表**——切换环境是否真的生效要另看 breadcrumb（`environment-workbench-header-breadcrumb-item__label`）里是否出现目标环境名
- 批量写完必须逐环境各抽一个变量回读，确认不是全部写进了同一张表（曾在“切换其实没生效”的情况下把 6 个环境的值全写进同一个表）