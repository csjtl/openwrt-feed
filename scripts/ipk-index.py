#!/usr/bin/env python3
import sys, os, gzip, hashlib, tarfile, io


def parse_ar(data):
    """解析 .ipk 的 ar 归档，返回 [(成员名, 内容), ...]"""
    if not data.startswith(b"!<arch>\n"):
        return None
    pos = 8
    members = []
    while pos + 60 <= len(data):
        hdr = data[pos:pos + 60]
        name = hdr[:16].decode("utf-8", "ignore").strip().rstrip("/")
        size_str = hdr[48:58].decode("utf-8", "ignore").strip()
        try:
            size = int(size_str)
        except ValueError:
            break
        pos += 60
        content = data[pos:pos + size]
        pos += size
        if pos % 2:
            pos += 1
        members.append((name, content))
    return members


def parse_ipk(path):
    """从 .ipk 中提取 control 文本"""
    with open(path, "rb") as f:
        data = f.read()

    members = parse_ar(data)
    if not members:
        return ""

    for name, content in members:
        if not name.startswith("control.tar"):
            continue

        mode = "r:*"
        if name.endswith(".gz"):
            mode = "r:gz"
        elif name.endswith(".xz"):
            mode = "r:xz"
        elif name.endswith(".bz2"):
            mode = "r:bz2"

        try:
            tf = tarfile.open(fileobj=io.BytesIO(content), mode=mode)
        except Exception:
            continue

        for m in tf.getmembers():
            if m.name in ("./control", "control"):
                return tf.extractfile(m).read().decode("utf-8", "ignore")
    return ""


def main():
    if len(sys.argv) < 2:
        print("usage: ipk-index.py <dir>", file=sys.stderr)
        sys.exit(1)

    out_dir = sys.argv[1]
    ipks = sorted(f for f in os.listdir(out_dir) if f.endswith(".ipk"))

    lines = []
    for fn in ipks:
        p = os.path.join(out_dir, fn)
        control = parse_ipk(p).strip()
        if not control:
            print(f"WARN: no control in {fn}", file=sys.stderr)
            continue

        size = os.path.getsize(p)
        sha = hashlib.sha256(open(p, "rb").read()).hexdigest()

        lines.append(control)
        lines.append(f"Filename: {fn}")
        lines.append(f"Size: {size}")
        lines.append(f"SHA256sum: {sha}")
        lines.append("")

    text = "\n".join(lines)

    with open(os.path.join(out_dir, "Packages"), "w") as f:
        f.write(text)

    with gzip.open(os.path.join(out_dir, "Packages.gz"), "wb") as g:
        g.write(text.encode())

    print(f"Indexed {len(ipks)} ipk -> {out_dir}")


if __name__ == "__main__":
    main()