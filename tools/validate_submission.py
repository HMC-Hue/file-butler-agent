"""最终提交包只读验收：不修改压缩包，不输出任何密钥内容。"""
from __future__ import annotations

import hashlib
import io
import re
import zipfile
from pathlib import Path

from docx import Document

ROOT = Path(__file__).resolve().parent.parent
ZIP_PATH = Path.home() / "Desktop" / "韩牧宸（标志性成果）.zip"
VIDEO_SOURCE = Path(
    r"C:\Users\崔丽娟\Documents\xwechat_files\wxid_aw0isr4fc1g922_127f\msg\video\2026-12\30c27eb6b09546c588f1705b2e1f411c_raw.mp4"
)
PREFIX = "韩牧宸（标志性成果）/"

checks: list[tuple[str, bool, str]] = []
warnings: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    checks.append((name, ok, detail))


def sha256_stream(stream) -> str:
    digest = hashlib.sha256()
    while True:
        chunk = stream.read(1024 * 1024)
        if not chunk:
            break
        digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    check("总包存在", ZIP_PATH.exists(), str(ZIP_PATH))
    if not ZIP_PATH.exists():
        return 1

    with zipfile.ZipFile(ZIP_PATH) as zf:
        names = zf.namelist()
        check("ZIP 完整性", zf.testzip() is None, f"{len(names)} 个文件")

        required = {
            "安装包": "01_安装包/文件管家_安装包.zip",
            "AI 使用说明 Word": "03_AI使用说明/AI使用说明.docx",
            "AI 使用说明 Markdown": "03_AI使用说明/AI使用说明.md",
            "演示视频": "04_演示视频/韩牧宸_演示视频.mp4",
            "源码目录": "05_源码/file-butler-agent/main.py",
            "仓库地址": "05_源码/仓库地址.txt",
            "迭代记录": "06_过程证据/ITERATIONS.md",
            "测试记录": "06_过程证据/测试记录.md",
        }
        for label, suffix in required.items():
            check(label, PREFIX + suffix in names)

        doc_candidates = [
            PREFIX + "02_作品说明文档/作品说明文档.docx",
            PREFIX + "02_作品说明文档/韩牧宸_作品说明文档.docx",
        ]
        doc_name = next((name for name in doc_candidates if name in names), None)
        check("作品说明文档", doc_name is not None)
        print_files = [name for name in names if "打印版" in name]
        if print_files:
            warnings.append("当前总包包含打印版文件：" + "、".join(
                name.rsplit("/", 1)[-1] for name in print_files))
        secret_files = [n for n in names if n.lower().endswith((".db", ".db-wal", ".db-shm"))]
        check("未包含数据库", not secret_files)
        secret_patterns = []
        for name in names:
            if name.lower().endswith((".py", ".md", ".txt", ".ps1", ".bat")):
                text = zf.read(name).decode("utf-8", "ignore")
                if re.search(r"sk-[A-Za-z0-9]{16,}", text):
                    secret_patterns.append(name)
        check("未发现明文 API Key", not secret_patterns)

        # 嵌套安装包及其关键文件
        installer_name = PREFIX + "01_安装包/文件管家_安装包.zip"
        with zipfile.ZipFile(io.BytesIO(zf.read(installer_name))) as installer:
            check("安装包内部完整性", installer.testzip() is None)
            installer_names = installer.namelist()
            check("主程序存在", "FileButler/FileButler.exe" in installer_names)
            check("安装脚本存在", "安装.bat" in installer_names and "安装.ps1" in installer_names)
            bat = installer.read("安装.bat")
            check("安装脚本为 Windows 换行", bat.count(b"\r\n") >= 4)
            ps1 = installer.read("安装.ps1").decode("utf-8-sig", "ignore")
            check("重装保留用户数据", "保留已有设置与示例数据" in ps1)

        # 说明书结构和作者信息
        doc = Document(io.BytesIO(zf.read(doc_name)))
        headings = [p.text for p in doc.paragraphs if p.text.startswith(
            ("一、", "二、", "三、", "四、", "五、", "六、", "七、", "八、", "九、", "十、"))]
        check("说明书十板块", len(headings) == 10, f"{len(headings)} 个")
        check("作者姓名正确", any("姓名：韩牧宸" in p.text for p in doc.paragraphs))
        check("视频文件名已写入", any("韩牧宸_演示视频.mp4" in p.text for p in doc.paragraphs))
        check("说明书截图完整", len(doc.inline_shapes) == 7, f"{len(doc.inline_shapes)} 张")

        # 视频与原文件逐字节一致
        video_name = PREFIX + "04_演示视频/韩牧宸_演示视频.mp4"
        if VIDEO_SOURCE.exists():
            with zf.open(video_name) as packed, VIDEO_SOURCE.open("rb") as original:
                same = sha256_stream(packed) == sha256_stream(original)
            check("视频与原文件一致", same)
        else:
            warnings.append("未找到原视频路径，跳过 SHA-256 对比")

        # 打包源码与工作区 app/ 代码一致
        mismatches = []
        for source in (ROOT / "app").rglob("*.py"):
            relative = source.relative_to(ROOT).as_posix()
            packed_name = PREFIX + "05_源码/file-butler-agent/" + relative
            if packed_name not in names or zf.read(packed_name) != source.read_bytes():
                mismatches.append(relative)
        check("源码为当前版本", not mismatches,
              "一致" if not mismatches else ", ".join(mismatches[:3]))

    warnings.append("视频原片 4 分 11 秒且未含失败场景，不完全符合课程视频要求")

    print(f"总包：{ZIP_PATH}")
    print(f"大小：{ZIP_PATH.stat().st_size / 1024 / 1024:.1f} MB")
    for name, ok, detail in checks:
        print(f"[{'OK' if ok else 'FAIL'}] {name}" + (f"：{detail}" if detail else ""))
    for warning in warnings:
        print(f"[WARN] {warning}")
    failed = [name for name, ok, _ in checks if not ok]
    print(f"\n通过 {sum(ok for _, ok, _ in checks)}/{len(checks)} 项")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
