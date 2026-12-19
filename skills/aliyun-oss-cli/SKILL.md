---
name: aliyun-oss-cli
description: Use when installing ossutil or managing Aliyun OSS via CLI.
version: 1.0.0
license: MIT
author: hermes
metadata:
  hermes:
    tags: [oss, ossutil, aliyun, alibaba-cloud, upload, download]
---

## When to Use

Installing ossutil, cloning an OSS credential config from another machine, verifying bucket access, or uploading/downloading objects (including multi-GB files) with ossutil on Linux.

## Install

1. Check what already exists (`which ossutil ossutil64`). When the credentials will be cloned from another machine, check that machine's version too and install the SAME major version locally — 1.x and 2.0 use different config-file formats, so a 2.0 binary cannot parse a 1.x `~/.ossutilconfig`.
2. Without passwordless sudo, skip the official installer (`install.sh` ends by copying into /usr/bin and dies there without sudo, and it cleans up its temp download) — download the zip directly and install into ~/.local/bin:

        curl -fsSL -O https://gosspublic.alicdn.com/ossutil/current/ossutil-linux-amd64.zip
        unzip ossutil-linux-amd64.zip
        cp ossutil-linux-amd64/ossutil ~/.local/bin/ && chmod 755 ~/.local/bin/ossutil

3. The download path is all-lowercase `linux-amd64` (the token comes from `uname`) even though docs tables print "Linux x86 64bit"; a guessed `Linux-amd64` or a versioned 1.x path `ossutil/<version>/...` returns 404/NoSuchKey. For 1.x only `ossutil/current/` works, and `ossutil/version.txt` prints the current 1.x version. ossutil 2.x zips live under `ossutil/v2/<version>/ossutil-<version>-linux-amd64.zip`.
4. Verify with `ossutil --version`. In non-interactive/background shells invoke it by absolute path (`~/.local/bin/ossutil`) — PATH there is not the interactive PATH.

## Configure

1. Clone a known-good setup from a machine that already has access (for example, a trusted workstation referenced as `<known-host>` in `~/.ssh/config`): `scp <known-host>:~/.ossutilconfig ~/.ossutilconfig`. The 1.x config is INI with `language`, `endpoint`, `accessKeyID`, `accessKeySecret`.
2. Never print the config unredacted: pipe it through `sed 's/\(accessKeySecret\s*=\).*/\1 ***REDACTED***/; s/\(accessKeyID\s*=\).*/\1 ***REDACTED***/' ~/.ossutilconfig` before displaying — AK/SK landing in scrollback or logs is a credential leak.
   - Hermes masks secrets in tool output, so a displayed value like `{{SECRET_abc123}}` can be the *mask*, not the file's content. Before concluding a credential file holds placeholders, read the raw bytes with a script and check the value's length and prefix (an AK starts with `LTAI`) — never infer real-vs-placeholder from the printed text.
3. This config is also a reusable credential source for other Alibaba Cloud CLIs on the same account: parse `accessKeyID` / `accessKeySecret` out of it programmatically and write them into the other tool's own config file, keeping the secret out of command lines and out of stdout. Check what the identity can actually do before assuming coverage — an OSS-scoped sub-user authenticates fine and is then denied (403 `Forbidden.RAM` / `ImplicitDeny`) on ECS, CS, or SWAS APIs.
3. The endpoint fixes the region (e.g. oss-cn-shanghai.aliyuncs.com); the same config works from any network but takes the public-endpoint route.

## Verify, then upload

1. Prove credentials/endpoint/permissions cheaply before any transfer: `ossutil ls oss://<bucket>/ | head` — one listing validates the whole config.
2. Check the destination prefix first: `ossutil ls oss://<bucket>/<prefix>/` prints "Object Number is: 0" when empty. `cp -f` silently overwrites an existing key, so confirm the prefix is empty or the key is intentionally replaceable before uploading.
3. For GB-scale files use a checkpoint dir on the same volume as the source so an interrupted upload resumes instead of restarting; note `-f` only forces overwrite — resumability comes from `--checkpoint-dir`:

        ossutil cp <local-file> oss://<bucket>/<key> -f --checkpoint-dir=<dir-beside-source>

4. Run multi-hour uploads as a background terminal process with notify-on-complete, and prove bytes are moving before walking away. In ossutil 1.7.x the checkpoint dir stays EMPTY during a healthy upload, so emptiness there does NOT mean it stalled: read `/proc/<pid>/io` `rchar` (counts all reads and must climb; `read_bytes` can stay 0 when pages come from page cache) and `ss -tnp | grep <pid>` (ESTAB connections to the OSS endpoint IP). Estimate ETA from the rchar delta over a timed interval, never from a guessed throughput figure.
5. 公网 multipart 上传出现 `use of closed network connection` 且进度停滞时，用同一 `--checkpoint-dir` 以默认并发断点续传，不要继续扩大 `--parallel`；高并发可能触发连接关闭。续传会先读取并核对已完成分片，此期间 `rchar` 增长但远端 OK size 可暂时不变，不要误判为重传或卡死。
6. After completion compare remote size with local (`ossutil ls oss://<bucket>/<key>` vs `stat -c %s <local>`) before reporting success. When parsing `ossutil ls` tabular output programmatically, size is field 5 (date, time, timezone, CST, size), not field 3.
7. Check the installed ossutil version before using version-specific flags. For example, ossutil 1.7.x has no `--retry-delay` flag (a hard `Bad flag` error kills the command chain); use plain `cp <file> oss://<key> -f --checkpoint-dir=<dir>` unless the installed version documents additional supported tuning flags.
8. Never clean up orphan multipart sessions with `ossutil rm oss://... -m -a` — the `-a` flag deletes the COMPLETED object too, not just uploadIds. Verify the loss immediately after (`ossutil ls oss://<bucket>/<prefix>/`) and re-upload from the local copy if the object vanished. To clear leftover uploadIds only, drop `-a`.
9. `sha256sum -c <file>.sha256` resolves the name inside the checksum file RELATIVE TO CWD, not to the .sha256 file's directory — `cd` into the file's dir first, or prefix names with a path in the script.
