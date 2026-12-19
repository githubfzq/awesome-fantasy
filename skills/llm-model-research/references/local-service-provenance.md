# Linux 模型服务溯源

## 从端口、GPU 找到进程

```bash
ss -ltnp '( sport = :8124 or sport = :8125 or sport = :8126 )'
nvidia-smi --query-gpu=index,uuid,name --format=csv
nvidia-smi --query-compute-apps=gpu_uuid,pid,process_name,used_memory --format=csv
ps -eo pid,ppid,args --width 300
```

端口按目标服务替换。用 UUID 连接两份 GPU 输出；显卡编号、框架设备编号与 CUDA_VISIBLE_DEVICES 重映射可能不同。

## 检查实际启动上下文

对已确认的 PID 执行：

```bash
readlink /proc/<PID>/cwd
readlink /proc/<PID>/exe
tr '\0' ' ' < /proc/<PID>/cmdline
tr '\0' '\n' < /proc/<PID>/environ | rg '^(CUDA_VISIBLE_DEVICES|HF_HOME|HF_HUB_CACHE|TRANSFORMERS_CACHE|MODEL[^=]*|CONDA_PREFIX|VIRTUAL_ENV|ORI_DEVICE|ORI_GPU|VELA_GPU)='
```

用文件读取工具读取 start.sh 和服务源码；搜索 from_pretrained、MODEL_PATH、base_path、InferenceSession 以及 argparse 默认值。先应用进程命令行显式参数，再分析源码默认值。解释器符号链接指向系统 Python 不代表未使用虚拟环境，应结合启动命令和 VIRTUAL_ENV 判断。

## 核实权重与启动方式

- ONNX 服务：确认 InferenceSession 的文件路径与 providers；CPUExecutionProvider 表示 CPU 推理。
- PaddleX：从启动日志确认缓存目录，常见位置是 ~/.paddlex/official_models/<模型名>/；检查 inference.pdiparams 等实际文件。
- Transformers 与适配器：分别检查模型目录和 base_path，使用 readlink -f、du -sh 核实真实位置和占用；不要把适配器体积当成整个模型体积。
- 检查启动脚本使用的是环境变量还是参数。例如脚本读取 VELA_GPU 后拼接 --device 时，应提供 VELA_GPU=0 bash start.sh；不能仅因 Python 服务接受 --device 就认为 shell 包装脚本也透传它。
- 区分 exec 前台服务与 nohup/setsid 后台服务，说明日志位置；不要为查询启动方式而再次启动正在监听的服务。
- 本机探活使用 curl --noproxy '*' --max-time 5 http://127.0.0.1:<port>/health，避免代理影响本地访问。

输出只列已验证的路径与命令。若无法确认由 systemd、容器或手动 shell 管理，明确这一点，不从 PPID=1 单独推断管理方式。
