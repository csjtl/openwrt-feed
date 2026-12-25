# OpenWrt 第三方软件源

基于 GitHub Actions 自动构建、签名并发布的 OpenWrt 第三方软件源，同时支持 **apk**（OpenWrt 25.12+）和 **ipk**（OpenWrt 24.10 及之前）两种格式。

- 源地址：`https://openwrt-feeds.tl8517.com`
- 构建触发：每天定时检查上游 Release，也支持手动触发
- 签名机制：EC P-256 私钥对 `packages.adb` 索引签名，路由器用公钥验签
- 发布目标：GitHub Pages（`gh-pages` 分支），远程服务器部署段已注释预留

---

## 目录结构

### 仓库（`main` 分支）

```text
.
├── .github/workflows/build-feed.yml   # 自动构建流水线
├── feeds/                             # 软件包清单（每包一个 yml）
│   ├── openclash.yml
│   └── passwall.yml
├── keys/
│   └── feed.pem                       # apk 验签公钥（公开）
├── scripts/
│   └── ipk-index.py                   # ipk 索引生成脚本
├── apk/.gitkeep
├── ipk/.gitkeep
├── .gitignore
└── README.md
```

### 发布产物（`gh-pages` 分支）

```text
gh-pages/
├── CNAME                              # 自定义域名
├── index.html                         # 根路径说明页
├── feed.pem                           # 公钥
├── apk/
│   └── all/
│       ├── packages.adb               # 已签名索引
│       └── *.apk
└── ipk/
    └── all/
        ├── Packages
        ├── Packages.gz
        └── *.ipk
```

---

## 路由器配置

### apk（OpenWrt 25.12+）

```bash
# 1. 下载并信任公钥
wget -O /etc/apk/keys/feed.pem \
  https://openwrt-feeds.tl8517.com/feed.pem

# 2. 添加软件源（必须精确指向 packages.adb）
echo "https://openwrt-feeds.tl8517.com/apk/all/packages.adb" \
  >> /etc/apk/repositories.d/customfeeds.list

# 3. 更新并安装
apk update
apk add luci-app-openclash
```

### ipk（OpenWrt 24.10 及之前）

```bash
# 添加软件源
echo "src/gz custom https://openwrt-feeds.tl8517.com/ipk/all" \
  >> /etc/opkg/customfeeds.conf

opkg update
opkg install luci-app-openclash
```

> ipk 索引当前未签名，如遇签名校验失败，可加 `--allow-untrusted` 参数。

---

## 追加新软件包

只需新增一个描述文件，无需修改 workflow。

**1. 在 `feeds/` 下新建 `<包名>.yml`**

```yaml
name: luci-app-passwall
repo: xiaorouji/openwrt-passwall
arch: all                 # 或 x86_64、aarch64_generic 等
assets:
  apk: "*.apk"            # 上游 Release 中 apk 的匹配规则，没有就删掉这行
  ipk: "*.ipk"            # 上游 Release 中 ipk 的匹配规则，没有就删掉这行
```

**2. 提交并推送**

```bash
git add feeds/passwall.yml
git commit -m "add passwall"
git push
```

workflow 会自动遍历 `feeds/*.yml`，拉取最新 Release，按 `arch` 分目录生成对应索引并发布。

### 字段说明

| 字段 | 必填 | 说明 |
| :--- | :--- | :--- |
| `name` | 是 | 包名，仅用于日志标识 |
| `repo` | 是 | 上游 GitHub 仓库，格式 `owner/repo` |
| `arch` | 否 | 架构目录名，默认 `all`；必须与 OpenWrt 架构标识一致（`x86_64`、`aarch64_generic` 等），**不能把下划线改成连字符** |
| `assets.apk` | 否 | 匹配 `.apk` 资产的正则/通配符，留空或删除则该格式跳过 |
| `assets.ipk` | 否 | 匹配 `.ipk` 资产的正则/通配符，留空或删除则该格式跳过 |

---

## 密钥管理

### 两套密钥，用途不同

| | **APK 签名密钥对** | **SSH 部署密钥对**（预留） |
| :--- | :--- | :--- |
| 算法 | EC prime256v1（P-256），PEM | ed25519，OpenSSH 格式 |
| 私钥存放 | GitHub Secret `FEED_SIGN_KEY` + 仓库外本地备份 | GitHub Secret `SSH_PRIVATE_KEY` |
| 公钥存放 | 仓库 `keys/feed.pem`，随源发布到路由器 `/etc/apk/keys/` | 服务器 `~/.ssh/authorized_keys` |
| 作用 | 签/验 `packages.adb` 索引 | Actions 登录服务器部署 |

**私钥只能有一个公钥**；公钥可以公开分发。私钥复制到哪台机器，哪台就能签名，不绑定设备。

### 生成 APK 签名密钥对

```bash
# 私钥（仓库外保存）
openssl ecparam -name prime256v1 -genkey -noout -out feed-private.pem

# 公钥（提交到仓库 keys/feed.pem）
openssl ec -in feed-private.pem -pubout -out keys/feed.pem
```

验证配对：

```bash
openssl ec -in ../apk-feed-secrets/feed-private.pem -pubout \
  | diff - keys/feed.pem && echo "配对正确"
```

### 存入 GitHub Secret

```bash
gh secret set FEED_SIGN_KEY < ../apk-feed-secrets/feed-private.pem
```

或网页 `Settings → Secrets and variables → Actions → New repository secret`，Name 填 `FEED_SIGN_KEY`，Value 粘贴私钥完整内容（含首尾 `-----BEGIN/END-----`）。

> **不要用 `echo`** 写多行 Secret，换行会被折叠。workflow 中用 `printf '%s\n'` 保留换行。

### 私钥更新

私钥一旦更换，**所有已配置该源的路由器必须手动重新下载新公钥**，否则 `apk update` 报 `UNTRUSTED signature`。

### 保护私钥

`.gitignore` 必须包含：

```text
*.pem
!keys/feed.pem
```

每次提交前用 `git status` 确认私钥不在待提交列表。

---

## 构建流水线说明

`.github/workflows/build-feed.yml` 的步骤：

1. **安装 yq** — 解析 `feeds/*.yml`
2. **遍历 feeds 拉取 Release** — 用 `gh api` 获取上游最新 Release，按 `assets.apk` / `assets.ipk` 匹配资产，分别放入 `staging/apk/<arch>/` 和 `staging/ipk/<arch>/`
3. **安装 apk-tools v3** — 从 Alpine edge 的 `apk-tools-static` 动态解析最新版本，解压出 `apk.static` 放入 `/usr/local/bin/apk`。**必须 v3.x**，v2 没有 `mkndx` 子命令，不兼容 `packages.adb`
4. **生成 apk 索引** — 对每个 `staging/apk/<arch>/` 执行 `apk mkndx --allow-untrusted --sign-key ... --output packages.adb *.apk`，随后 `apk adbdump | grep '# sig'` 校验签名
5. **生成 ipk 索引** — 对每个 `staging/ipk/<arch>/` 执行 `scripts/ipk-index.py`
6. **复制公钥** — `keys/feed.pem` 放入 `staging/` 根目录
7. **发布到 gh-pages** — 用 `peaceiris/actions-gh-pages` 推送 `staging/` 到 `gh-pages` 分支
8. **远程服务器部署** — rsync 段已注释，启用后配置 `SSH_HOST`、`SSH_USER`、`SSH_PRIVATE_KEY`、`SSH_KNOWN_HOSTS`、`DEPLOY_PATH`

### 触发方式

- `schedule`：每天 UTC 03:00 自动运行
- `workflow_dispatch`：手动触发
- `push`：`feeds/`、`scripts/`、workflow 文件变化时触发

### 手动触发

`Actions → Build APK/IPK Feed → Run workflow`

---

## GitHub Pages 与自定义域名

1. 仓库 `Settings → Pages`
2. Source 选 **Deploy from a branch**
3. Branch 选 **`gh-pages`**，目录选 **`/ (root)`**
4. Custom domain 填 `openwrt-feeds.tl8517.com`，Save
5. 检查通过后勾选 **Enforce HTTPS**

DNS 端（Namecheap）：

| Type | Host | Value | TTL |
| :--- | :--- | :--- | :--- |
| CNAME | `openwrt-feeds` | `<用户名>.github.io` | 自动或 300 |

注意：
- `gh-pages` 分支根目录必须有 `CNAME` 文件，内容为完整域名 `openwrt-feeds.tl8517.com`
- `Host` 只填子域名前缀 `openwrt-feeds`，不要填完整域名
- `Value` 只填 `<用户名>.github.io`，不要带仓库名
- 不要为该子域名添加冲突的 `A` / `AAAA` 记录
- 若 HTTPS 无法勾选，通常证书还在签发（等 1 小时以上），或 `CAA` 记录未允许 `letsencrypt.org`

---

## 本地维护与验证

### 手动生成 apk 索引（本地预演）

```bash
docker run --rm -v "$PWD":/work -w /work alpine:edge sh -c '
  apk add --no-cache apk-tools &&
  apk --version &&
  apk mkndx --allow-untrusted \
    --sign-key /path/to/feed-private.pem \
    --output /tmp/packages.adb /work/keys/feed.pem &&
  apk adbdump /tmp/packages.adb | grep "# sig"
'
```

### 检查签名后的索引

```bash
git show origin/gh-pages:apk/all/packages.adb > /tmp/packages.adb
apk adbdump /tmp/packages.adb
```

### 检查公私钥是否配对

```bash
openssl ec -in feed-private.pem -pubout | diff - keys/feed.pem && echo OK
```

### 查看 Secret 内容是否损坏

```yaml
- name: Check signing key format
  run: |
    printf '%s\n' "${{ secrets.FEED_SIGN_KEY }}" > /tmp/check.pem
    head -1 /tmp/check.pem | grep -q 'PRIVATE KEY' \
      || { echo "ERROR: FEED_SIGN_KEY 格式异常或换行损坏"; exit 1; }
```

---

## 排错清单

| 现象 | 可能原因 | 处理 |
| :--- | :--- | :--- |
| `E: Unable to locate package apk-tools` | Ubuntu apt 源没有 apk-tools | 不用 apt，改为下载 `apk.static` 或 Alpine 包 |
| `curl 404` 下载 `apk-tools-static-2.14.x-rY.apk` | Alpine 已下架旧构建 | 用 APKINDEX 动态解析当前版本 |
| `apk: unrecognized option: sign-key` | 拿到的是 apk-tools v2 | 必须换 v3（Alpine edge 或 OpenWrt SDK host） |
| `sudo: preserving the entire environment is not supported` | Ubuntu 26.04 的 `sudo-rs` 不支持 `-E` | 弃用 `jirutka/setup-alpine`，直接下载 `apk.static` |
| `UNTRUSTED signature`（路由器端） | 公钥未更新、未放入 `/etc/apk/keys/`、或索引未签名 | 重新 `wget feed.pem`，确认 `adbdump` 有 `# sig` |
| 自定义域名 404 | `gh-pages` 根目录缺 `CNAME` 或 `index.html` | 补文件，重新部署 |
| 无法勾选 Enforce HTTPS | 证书未签发 | 删除再重填自定义域名触发签发；检查 CAA 记录 |
| 包在索引里但下载 404 | 服务器残留旧索引，或 `--delete` 未生效 | 确认发布目录与索引一致 |
| 根路径 404 | GitHub Pages 不提供目录列表 | 放 `index.html`，不影响路由器使用 |
| `Host key verification failed` | `SSH_KNOWN_HOSTS` 与服务器不匹配 | 用 `ssh-keyscan -H` 重新获取并更新 Secret |

---

## 已知事项

- **根路径 404**：GitHub Pages 不提供目录列表，根路径必须有 `index.html`。该文件已包含在发布产物中，不影响路由器使用。
- **索引缓存**：`packages.adb` 和 `Packages` 建议在反代/CDN 上禁用缓存，避免路由器拿到旧索引；`.apk` / `.ipk` 可长缓存。
- **apk 源 URL 必须精确指向 `packages.adb`**，只写目录路径会导致客户端探测旧格式失败。
- **架构目录名必须使用 OpenWrt 原样标识**（`x86_64`、`aarch64_generic` 等），不能把 `_` 换成 `-`。
- **ipk 索引未签名**，客户端需要 `--allow-untrusted`，或后续接入 `usign` 生成 `Packages.sig`。
- **远程服务器部署**：workflow 中 rsync 段已注释，启用后在 Secrets 中配置 `SSH_HOST`、`SSH_USER`、`SSH_PRIVATE_KEY`、`SSH_KNOWN_HOSTS`、`DEPLOY_PATH` 即可切换发布目标。