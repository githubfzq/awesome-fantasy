# 容器数据卷大目录备份到本地(打包/下载/校验/清理)

适用:关容器前把挂载卷上的大目录(几十 GB)落到本地,新容器再上传恢复。全程 Jupyter Server API,无需面板。

## 1. 侦察

- `du -sh <dir>`、`df -h <dir>`:确认实际大小和可写空间。tar 分片写到**卷上空间充裕的路径**,不要写容器 overlay 根盘(通常只剩几十 GB)。
- `GET /api/contents/?content=1` 探 contents root,确认 `/files/` 直链的路径映射:root 下有什么目录,`/files/<root下相对路径>` 就能下什么。用小探针文件实测 200 再开始。
- 压缩器:远端有 `zstd` 就用 `tar -I 'zstd -3 -T0'`(多线程,36G→15G 级别;若内容全是 wheel/zip 压缩比低但速度仍远快于 gzip)。

## 2. 打包 + 分片 + md5 清单(后台 setsid)

```bash
target=/input0/uv_backup   # 放在卷上
mkdir -p $target
setsid nohup bash -c '
  tar -I "zstd -3 -T0" -cf - -C /input0 uv_cache \
    | split -b 4G - $target/uv_cache.tar.zst.part_
  cd $target && md5sum *.part_* > md5.txt && touch DONE
' > $target/pack.log 2>&1 < /dev/null &
```

- 管道直分片,**不要先落整包再 split**(体积翻倍,会撑爆目标盘)。
- 等待:轮询 `DONE` 标志文件;`du` 20 秒不动 + md5.txt 行数 = 分片数 即完成。
- 首片下载测速:4GB 约 100s(≈40MB/s)时,一片一次调用刚好在单次执行时限内;更慢则再细分片。

## 3. 本地逐片下载 + 校验

```python
# 每 4GB 片一次调用(~107s),用 .tmp 中转、md5 过了才 os.replace 成品名,
# 超时中断不会留下和成品混在一起的半截文件
url = f"{base}/files/input/input0/uv_backup/{part}?token={TOKEN}"
```

- 逐片 `hashlib.md5` 比对远端 md5.txt;重入安全:每次调用先校验已有成品,跳过已完成的片。
- 全部片校验后,本地 `cat part_* | zstd -t` 做全流完整性测试,再 `tar -tf | head` 确认顶层路径。

## 4. 远端清理

- `rm -rf` 几十 GB 的 ceph 目录可能超过单次调用时限:命令发出去后轮询 `du -sh`/`ls` 确认,别等在同一个调用里。
- 清理后核对 `df`、目录清单,并复核容器内后台服务仍存活。
- 把备份位置、md5、恢复三步写进远端的项目记录脚本(preflight.sh 类),本地 README.md 同步一份。

## 5. 新容器恢复

1. 分片上传到卷上(4GB 分片比整包好传:面板拖拽或 contents API)
2. `md5sum -c md5.txt`
3. `cat part_* | zstd -d -T0 | tar -xf - -C <卷根>`(打包时 `-C <卷根>` 使顶层路径即目录名)
4. 删分片,确认目录大小与原值一致
