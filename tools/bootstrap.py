"""离线依赖引导器：绕过 pip，用标准库下载 wheel 并解包到 vendor/。

背景：本机沙箱环境下 pip 的临时解包目录会被拒绝写入（Errno 13），
但普通文件写入与 HTTPS 访问正常，因此直接下载 wheel 后 zipfile 解包。

用法：
    python tools/bootstrap.py pywebview pythonnet ...
    python tools/bootstrap.py --meta pywebview    # 只打印依赖，不安装
"""
from __future__ import annotations

import json
import re
import sys
import sysconfig
import urllib.request
import zipfile
from pathlib import Path

try:  # Windows 控制台默认 GBK，统一转 UTF-8 输出
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass

ROOT = Path(__file__).resolve().parent.parent
VENDOR = ROOT / "vendor"
WHEELS = ROOT / "wheels"

# 优先国内镜像（官方源在本机网络下经常读超时），失败再退回官方
MIRRORS = [
    "https://pypi.tuna.tsinghua.edu.cn",
    "https://pypi.org",
]

# 当前解释器标签
CPY = f"cp{sys.version_info.major}{sys.version_info.minor}"
PLAT = "win_amd64"
PYTAG = f"py{sys.version_info.major}"


def http_json(url: str) -> dict:
    last: Exception | None = None
    for base in MIRRORS:
        target = url.format(base=base)
        for attempt in range(2):
            try:
                req = urllib.request.Request(target, headers={"User-Agent": "bootstrap/1.0"})
                with urllib.request.urlopen(req, timeout=30) as resp:
                    return json.load(resp)
            except Exception as exc:  # noqa: BLE001
                last = exc
    raise RuntimeError(f"无法获取包元数据（所有镜像均失败）: {last}")


def parse_filename(fn: str) -> dict:
    """解析 wheel 文件名，返回 {name, version, pytags, abitags, plattags}。"""
    stem = fn[: -len(".whl")] if fn.endswith(".whl") else fn
    parts = stem.split("-")
    if len(parts) < 5:
        return {}
    name, version = parts[0], parts[1]
    pytags = parts[-3].split(".")
    abitags = parts[-2].split(".")
    plattags = parts[-1].split(".")
    return {
        "name": name,
        "version": version,
        "pytags": pytags,
        "abitags": abitags,
        "plattags": plattags,
        "file": fn,
    }


def score_wheel(info: dict) -> int:
    """越大越优先；-1 表示不适用。"""
    py, abi, plat = info["pytags"], info["abitags"], info["plattags"]
    if "any" in plat:
        # 纯 Python 包（可能带多版本解释器标签，如 cp311.cp312...）
        if CPY in py:
            return 70
        if any(t in (PYTAG, "py2.py3", f"py2.{PYTAG}") for t in py):
            return 60
        return -1
    if PLAT not in plat:
        return -1
    if CPY in abi and CPY in py:
        return 100
    if "abi3" in abi:
        return 80
    if any(t in (PYTAG, "py2.py3") for t in py):
        return 50
    return -1


def pick_wheel(pkg: str, want_version: str | None = None) -> dict:
    meta = http_json("{base}/pypi/" + pkg + "/json")
    version = want_version or meta["info"]["version"]
    files = meta.get("releases", {}).get(version) or meta["urls"]
    best, best_score = None, -1
    for item in files:
        if not item["filename"].endswith(".whl"):
            continue
        info = parse_filename(item["filename"])
        if not info:
            continue
        s = score_wheel(info)
        if s > best_score:
            best, best_score = item, s
    if best is None:
        raise RuntimeError(f"找不到适用于本机的 wheel: {pkg}=={version}")
    return {"url": best["url"], "filename": best["filename"], "version": version, "name": pkg}


def pick_sdist(pkg: str, want_version: str | None = None) -> dict:
    """没有可用 wheel 时退回源码包。"""
    meta = http_json("{base}/pypi/" + pkg + "/json")
    version = want_version or meta["info"]["version"]
    files = meta.get("releases", {}).get(version) or meta["urls"]
    for item in files:
        fn = item["filename"]
        if fn.endswith((".tar.gz", ".zip")):
            return {"url": item["url"], "filename": fn, "version": version, "name": pkg}
    raise RuntimeError(f"没有可用于 {pkg}=={version} 的分发包")


def install_sdist(pkg: str, spec_version: str | None) -> bool:
    """从源码包中逐文件提取目标模块到 vendor（不用 extractall，规避目录属性问题）。"""
    import tarfile

    pick = pick_sdist(pkg, spec_version)
    archive = download(pick["url"], WHEELS / pick["filename"])
    norm = pkg.lower().replace("-", "_")
    pkg_marker = f"/{norm}/"
    single_marker = f"/{norm}.py"
    written = 0
    with tarfile.open(archive) as tf:
        for member in tf.getmembers():
            if not member.isfile():
                continue
            name = "/" + member.name.lstrip("/")
            payload_file = tf.extractfile(member)
            if payload_file is None:
                continue
            if pkg_marker in name:
                rel = name.split(pkg_marker, 1)[1]
                dest = VENDOR / norm / rel
            elif name.endswith(single_marker):
                dest = VENDOR / f"{norm}.py"
            else:
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(payload_file.read())
            written += 1
    if written:
        print(f"  [ok] {pick['filename']} -> {norm} ({written} files)")
        return True
    print(f"  ! {pkg}: 源码包内未找到模块 {norm}")
    return False


def download(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    print(f"  [get] {dest.name}")
    # 镜像优先；官方 URL 失败时按文件名到镜像重拼
    candidates = [url]
    fname = url.rsplit("/", 1)[-1]
    for base in MIRRORS:
        if "files.pythonhosted.org" in url:
            candidates.append(f"{base}/packages/source/{fname[0]}/{fname}")
    last: Exception | None = None
    for target in candidates:
        try:
            req = urllib.request.Request(target, headers={"User-Agent": "bootstrap/1.0"})
            with urllib.request.urlopen(req, timeout=60) as resp, open(dest, "wb") as f:
                while True:
                    chunk = resp.read(256 * 1024)
                    if not chunk:
                        break
                    f.write(chunk)
            return dest
        except Exception as exc:  # noqa: BLE001
            last = exc
            dest.unlink(missing_ok=True)
    raise RuntimeError(f"下载失败 {fname}: {last}")
    return dest


def requires_from_wheel(wheel: Path) -> list[str]:
    """读取 wheel 内 METADATA 的 Requires-Dist。"""
    with zipfile.ZipFile(wheel) as zf:
        meta_name = next((n for n in zf.namelist() if n.endswith(".dist-info/METADATA")), None)
        if not meta_name:
            return []
        text = zf.read(meta_name).decode("utf-8", "replace")
    out = []
    for line in text.splitlines():
        if line.startswith("Requires-Dist:"):
            out.append(line.split(":", 1)[1].strip())
    return out


def marker_ok(expr: str) -> bool:
    """极简环境标记求值：只处理常见 and/or/比较。无法判断时视为需要。"""
    if not expr:
        return True
    env = {
        "python_version": f"{sys.version_info.major}.{sys.version_info.minor}",
        "python_full_version": sys.version.split()[0],
        "os_name": "nt" if sys.platform == "win32" else "posix",
        "sys_platform": sys.platform,
        "platform_system": "Windows",
        "platform_machine": sysconfig.get_platform().split("-")[-1] or "AMD64",
        "extra": "",
    }

    def cmp_one(tok: str) -> bool:
        tok = tok.strip()
        m = re.match(r'^(\w+)\s*(==|!=|>=|<=|>|<|~=)\s*["\']([^"\']*)["\']$', tok)
        if not m:
            return True
        key, op, val = m.groups()
        if key not in env:
            return True
        try:
            lhs, rhs = env[key], val
            if op == "==":
                return lhs == rhs
            if op == "!=":
                return lhs != rhs
            if op in (">=", "<=", ">", "<"):
                a, b = (float(lhs), float(rhs)) if lhs.replace(".", "").isdigit() else (lhs, rhs)
                return {">=": a >= b, "<=": a <= b, ">": a > b, "<": a < b}[op]
            if op == "~=":
                return lhs == rhs
        except Exception:
            return True
        return True

    for or_part in re.split(r"\bor\b", expr):
        ands = re.split(r"\band\b", or_part)
        if all(cmp_one(a) for a in ands):
            return True
    return False


def dep_name(spec: str) -> str | None:
    """从 Requires-Dist 里取出包名，附带版本要求。"""
    spec = spec.split(";")[0].strip()
    m = re.match(r"^([A-Za-z0-9_.\-]+)\s*(.*)$", spec)
    if not m:
        return None
    return m.group(1)


def install(specs: list[str]) -> None:
    VENDOR.mkdir(parents=True, exist_ok=True)
    WHEELS.mkdir(parents=True, exist_ok=True)
    done: set[str] = set()
    queue = list(specs)
    while queue:
        spec = queue.pop(0)
        name, _, wanted = spec.partition("==")
        key = name.lower().replace("_", "-")
        if key in done:
            continue
        done.add(key)
        try:
            pick = pick_wheel(name, wanted or None)
        except Exception as exc:  # noqa: BLE001
            print(f"  ! {name}: {exc}")
            if install_sdist(name, wanted or None):
                continue
            continue
        wheel = download(pick["url"], WHEELS / pick["filename"])
        print(f"  [ok] {pick['filename']}")
        with zipfile.ZipFile(wheel) as zf:
            zf.extractall(VENDOR)
        for req in requires_from_wheel(wheel):
            if ";" in req and not marker_ok(req.split(";", 1)[1]):
                continue
            dn = dep_name(req)
            if dn and dn.lower().replace("_", "-") not in done:
                queue.append(dn)
    print(f"\n完成，依赖已解包到: {VENDOR}")


def show_meta(pkgs: list[str]) -> None:
    for pkg in pkgs:
        pick = pick_wheel(pkg)
        wheel = download(pick["url"], WHEELS / pick["filename"])
        print(f"{pkg}=={pick['version']}")
        for req in requires_from_wheel(wheel):
            print(f"    {req}")


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(1)
    if args[0] == "--meta":
        show_meta(args[1:])
    else:
        install(args)
