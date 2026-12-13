"""环境自检：验证 vendor 依赖能否导入、.NET 运行时能否加载。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "vendor"))

print(f"python  {sys.version.split()[0]}  {sys.executable}")
print(f"vendor  {ROOT / 'vendor'}")

for mod in ("cffi", "webview", "clr_loader", "proxy_tools", "bottle"):
    try:
        __import__(mod)
        print(f"  [ok]   {mod}")
    except Exception as exc:  # noqa: BLE001
        print(f"  [FAIL] {mod}: {type(exc).__name__}: {exc}")

runtime = os.environ.get("PYTHONNET_RUNTIME", "(default)")
print(f"\nPYTHONNET_RUNTIME = {runtime}")
try:
    import clr  # noqa: F401

    print("  [ok]   pythonnet / clr 已加载")
    import System  # type: ignore

    print(f"  .NET   {System.Environment.Version}")
except Exception as exc:  # noqa: BLE001
    print(f"  [FAIL] pythonnet: {type(exc).__name__}: {exc}")
