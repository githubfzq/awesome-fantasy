# OpenBayes 文档要点（aillmp.cmft.com/docs/cli/，内网须用 browser 读）

- `/docs/cli/` 介绍：子命令 data（数据集）/ gear（容器）/ login / logout / ssh / status / upgrade / org；`bayes gear run task -f -- python main.py` 创建脚本任务并上传当前目录代码；Jupyter 工作空间内已集成 bayes。
- `/docs/cli/install/`：`brew install signcl/tap/bayes`；release 资产命名 `<os>_<arch>.zip`；GitHub releases 仓库 signcl/bayes-releases。
- `/docs/cli/login/`：`bayes login`（交互）；`bayes org ls` / `bayes org switch <org>` 切组织；`bayes status` 显示当前环境/组织/用户名/邮箱；`bayes logout`。
- `/docs/cli/config-file/`：openbayes.yaml 基本字段 data_bindings / resource / env / command / parameters。data 形如 `<user>/<dataset>/<version>` 或 `<user>/jobs/<job-id>/output`；绑定路径 /input0–/input2 只读（绑定快）、/output 可写（有额外拷贝与存储开销）；parameters 以 `--key=value` 追加到入口命令。
- 上游 openbayes.com/docs/cli（较新）：login 支持 `--web` 浏览器授权与环境变量 `OPENBAYES_TOKEN` / `OPENBAYES_USER` / `OPENBAYES_ORG`；openbayes.yaml parameters 支持 `is_secret: true` + `source: env` 从本地环境变量注入敏感参数。
