# automation_deploy_idp — 私有化部署配置仓库

Repo: `git@git.1datatech.cn:ai/ocr/automation_deploy_idp.git` (GitLab, SSH only from this network).
Per-customer work happens on a per-customer branch, e.g. `deploy/feiliks`; `master` is archive-only.

## Layout

    <customer>/<version>/
      unifyConfig.unify          # 客户层配置来源（交付时对应目标机运行时文件）
      nginx/  ai-config/  cube-recog-center/  customer-center/
      doc-recog-admin/  template-center/
      idp/                       # 真正的部署包
        idp.sh
        compose/                 # ~77 个 docker-compose-*.yml
        conf/
          default-config.txt     # 路径与 TAG 的唯一来源
          appconf/unifyConfig.unify   # 唯一会被拷进 IDP_CONF 的那份
          source/{mysql,mongo,redis,rocketmq}/   # 中间件初始化模板
          my.cnf  docker.service
        scripts/                 # idp_conf.sh install_idp.sh mysql_conf.sh ... exec_sql.sh

`.gitignore` excludes `**/images/*.tar` and `**/docker/*.tgz` → 镜像包与 docker.tgz 不在仓库里，
必须随交付包另行提供。

## IDP_CONF 是怎么来的

`conf/default-config.txt`：

    INSTALL_DIR=/data/idp
    IDP_DIR=${INSTALL_DIR}/idp      -> /data/idp/idp
    IDP_CONF=${IDP_DIR}/conf        -> /data/idp/idp/conf
    IDP_DATA=${IDP_DIR}/data
    TAG=publish_feiliks_1.0.0
    （末尾 export 全部变量）

`scripts/idp_conf.sh`（由 `install_idp.sh` 调用）：

    if [ ! -d ${IDP_DIR} ]; then
        mkdir -p ${IDP_DIR} ${IDP_CONF} ${IDP_DATA}
        cp ${conf_dir}/appconf/unifyConfig.unify ${IDP_CONF}
    else
        echo "idp already exist , skip！！"
    fi

`scripts/upgrade.sh` 同样执行 `mkdir -p ${IDP_CONF}; cp ${conf_dir}/appconf/unifyConfig.unify ${IDP_CONF}`。

所以 IDP_CONF 目录里最终只有 `unifyConfig.unify` 一个文件，它有两个下游用途：
1. 所有业务 compose 把 `${IDP_CONF}/unifyConfig.unify` 挂进容器（挂载点各服务不同）。
2. 中间件脚本用 jq 从中取密码写 conf.txt：
   - mysql_conf.sh → `.SQL_DB_CONFIG.BACKEND.COMMON.CONFIG.PASSWORD`
   - mongo_conf.sh → `.NO_SQL_DB_CONFIG.BACKEND.COMMON.CONFIG.PASSWORD`
   - minio_conf.sh → `.FILE_STORAGE_CONFIG.BACKEND.COMMON.CONFIG.SECRET_KEY`
   - redis_conf.sh → `.CACHE_CONFIG.BACKEND.COMMON.CONFIG.PASSWORD`

## idp.sh 调用链

    ./idp.sh <action> [App]
      设 BASE_DIR=脚本所在目录，导出 docker_dir/compose_dir/conf_dir/scripts_dir/images_dir
      source scripts/init.sh        （echo_idp / echo_red|green|yellow / post_install）
      source conf/default-config.txt （IDP_CONF 等路径 + TAG，全部 export）
      main() case 分发：
        install → bash scripts/install_idp.sh
                  echo_idp 横幅
                  load_images.sh          docker load < ${images_dir}/image.tar
                  交互输入访问域名 URL（空则 http://<本机IP>），export URL/HOST/Domain
                  bash scripts/idp_conf.sh   ← IDP_CONF 在此诞生
                  写 compose/.env：echo "TAG=${TAG}" > ${compose_dir}/.env
                  交互：客户是否自带中间件；若 YES 依次
                    mysql_conf.sh → minio_conf.sh → mongo_conf.sh → rocketmq_conf.sh → redis_conf.sh
                  post_install
        start   → 必要时 docker network create -d bridge idp，然后逐个
                   docker-compose -f docker-compose-<name>.yml -p <name> up -d
                   （参数 "main" 跳过中间件；带其它参数只启单个服务）
        stop / down → 对同一批 compose 文件 stop / down
        restart → down $App + start $App
        upgrade → down $App → upgrade.sh（加载 images/<tag>、重新 cp appconf/unifyConfig.unify
                    到 IDP_CONF、重写 .env）→ start $App
        exec_sql → scripts/exec_sql.sh（从 conf/source/mysql 选 SQL，source
                    /data/idp/mysql/conf/conf.txt 后灌库）
        backup / restore → scripts/backup.sh、restore.sh
        status → docker ps；stats → docker stats --no-stream

## 关键漂移：两份 unifyConfig.unify

同一客户配置在仓库里存在两份：
- `<customer>/<version>/unifyConfig.unify`（客户层配置来源；交付复制约定是覆盖目标机 `/data/idp/idp/conf/unifyConfig.unify`）
- `<customer>/<version>/idp/conf/appconf/unifyConfig.unify`（包内模板；交付时覆盖目标机 `/opt/idp/conf/appconf/unifyConfig.unify`，再由 install/upgrade 复制到运行时）

`idp.sh` 本身不读取客户层文件：首次 install 且 `IDP_DIR` 不存在时会从包内 appconf
初始化运行时，任何 App 的 upgrade 都会无条件从 appconf 覆盖运行时；
start/stop/down/restart 不复制。交付同步时按上述两条对应关系分别复制，不要交叉覆盖。

改客户层那份**不会**影响实际部署；两份会长期漂移（实测 feiliks 的 mongo 密码、MQ 的
`INSTANCE_ID`→`INSTANCEID`、`sys.middle.oss.mongo.uri` 缺 user、OSS ENDPOINT、OCR/checkbox
URL 等修复都只落在客户层）。

核对方法：

    git show HEAD:<customer>/<version>/unifyConfig.unify > /tmp/top.unify
    diff /tmp/top.unify <customer>/<version>/idp/conf/appconf/unifyConfig.unify

任何配置改动都要同时落两份（客户层 + 部署包 appconf），否则交付包与归档不一致。

## unifyConfig 的地址键结构

全局配置里每个后端服务的地址放在：

    SERVER_URL_CONFIG → AI → <DEPLOY_ENV> → COMMON → CONFIG → {<服务键>: <地址>}

同一段里既可能有 `NAME`（服务名）也有 `CONFIG`（键值表）；业务服务读的是 `CONFIG` 那一层。

地址键名是与外部消费方代码的契约，不是部署侧可以自选的名字。feiliks 目前的相关键：

    OCR_SERVING        -> http://ocr_serving:6666/...        老 ocr_serving
    PADDLE_OCR_URL     -> http://paddleocr-vl:8080/general_ocr/end2end   当前 PP-OCRv6 单容器栈
    CHECKBOX_DETECTOR_URL
    FILE_CONVERTER_URL -> 独立的文件转换服务，与两套 OCR 栈无关

当前 `deploy/feiliks` 已切换到 rebase 自 pocr_hps `prod` 的单镜像单容器流程：
`paddleocr-vl` 同容器串联 Triton 与网关，只加载 OCR 产线，不再部署旧版
`paddleocr-vl-api` / `paddleocr-vl-tritonserver` / `paddleocr-vlm-server`。
PP-OCRv6 官方权重烘入镜像，只挂载 docTR `/app/models`；不要挂载空的
`/root/.paddlex`，否则会遮住镜像内权重。旧三容器升级时还要同步更新
`PADDLE_OCR_URL` 的 Docker DNS 主机名并重启消费方。

`PADDLE_OCR_URL` 的拼写必须与消费方 `doc_parser` 源码里的
`get_url_client('PADDLE_OCR_URL')` 一致；写成 `PADDLEOCR_SERVING` 这类近义名，
JSON 校验会过、交付也会过，但运行时报 KeyError。

消费方侧的新链接入与分支移植流程见 `release-branch-feature-porting` 技能。

## 仓库内已知的坑（脚本写死，不是推测）

- `install_idp.sh` 里 `install_docker.sh` 与 `nginx_conf.sh` 两行是注释掉的：jq 不会自动安装
  （但 mysql/mongo/minio/redis_conf.sh 都要用 jq 取密码），nginx 配置也不会自动落到
  `/data/idp/nginx/conf/default.conf` —— 客户层的 `nginx/default.conf` 需自行拷到 `${NGINX_CONF}`。
- `idp/images`、`idp/docker` 不在仓库中 → install 第一步 load_images.sh 会因缺 image.tar 失败。
- 少数 compose 文件写死镜像 tag（nginx/cube-recog/template_engine/ocr_serving/
  checkbox_detector/shipping_ports_standardize 为 publish_feiliks_1.0.x），其余走 `${TAG}`，
  而 `.env` 里 TAG=publish_feiliks_1.0.0，版本号并不统一。
- `backup.sh` / `restore.sh` source 的是 `/data/robot/mysql/conf/conf.txt`、
  `/data/robot/mongodb/conf/conf.txt`、`cd /data/robot/minio`（旧 robot 目录），
  与现在的 INSTALL_DIR=/data/idp 不一致，backup/restore 会失败；exec_sql.sh 用 /data/idp 路径，是对的。
- `IDP_DATA`（/data/idp/idp/data）被创建但全仓库无任何 compose/脚本引用。
- `compose/` 下大量 `_1.yml` / `_2.yml` 结尾的临时调试配置已从 git 删除；新增 compose 文件
  不要带这种后缀。
