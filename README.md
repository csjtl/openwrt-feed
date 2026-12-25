# OpenWrt APK/IPK Feed

自动构建的 OpenWrt 第三方软件源。

## 使用

### apk（OpenWrt 25.12+）

```bash
wget -O /etc/apk/keys/feed.pem https://<owner>.github.io/<repo>/feed.pem
echo "https://<owner>.github.io/<repo>/apk/all/packages.adb" \
  >> /etc/apk/repositories.d/customfeeds.list
apk update
```

### ipk（OpenWrt 24.10 及之前）

```bash
echo "src/gz custom https://<owner>.github.io/<repo>/ipk/all" \
  >> /etc/opkg/customfeeds.conf
opkg update
```

## 追加软件包

在 feeds/ 下新建一个 yml 文件，填写 name、repo、arch、assets.apk、assets.ipk，提交后 workflow 自动构建并发布。

text

---

## 7. 追加新包的操作

只需两步：

1. 在 `feeds/` 下新建 `xxx.yml`：

```yaml
name: luci-app-xxx
repo: owner/repo
arch: all
assets:
  apk: "*.apk"
  ipk: "*.ipk"
```
git add feeds/xxx.yml && git commit -m "add xxx" && git push

workflow 会自动遍历 feeds/*.yml，按 arch 分目录拉取 .apk 和 .ipk，生成各自的索引并发布。如果某个包只有 apk、没有 ipk，把 assets.ipk 删掉或留空即可，workflow 会跳过。
