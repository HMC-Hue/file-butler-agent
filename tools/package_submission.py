"""整理课程最终提交包：韩牧宸（标志性成果）.zip。

只包含源码和文档，不复制 data/（其中可能有 API Key）、vendor/、构建缓存。
"""
from __future__ import annotations

import shutil
import time
import zipfile
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
STAGE = ROOT / ".submission" / f"韩牧宸（标志性成果）_{int(time.time())}"
DESKTOP = Path.home() / "Desktop"
OUT_ZIP = DESKTOP / "韩牧宸（标志性成果）.zip"
VIDEO_SOURCE = Path(
    r"C:\Users\崔丽娟\Documents\xwechat_files\wxid_aw0isr4fc1g922_127f\msg\video\2026-12\30c27eb6b09546c588f1705b2e1f411c_raw.mp4"
)


def font(run, size=10.5, bold=False):
    run.font.name = "Calibri"
    run.font.size = Pt(size)
    run.font.bold = bold
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "微软雅黑")


def markdown_to_docx(source: Path, dest: Path) -> None:
    """把 AI 使用说明 Markdown 转成易读的 Word（保留标题、列表和表格）。"""
    lines = source.read_text(encoding="utf-8").splitlines()
    doc = Document()
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)
    normal.element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "微软雅黑")
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        if not line:
            i += 1
            continue
        if line.startswith("|") and i + 1 < len(lines) and set(lines[i + 1].replace("|", "").strip()) <= {"-", ":", " "}:
            rows = []
            header = [c.strip() for c in line.strip("|").split("|")]
            i += 2
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c.strip() for c in lines[i].strip("|").split("|")])
                i += 1
            table = doc.add_table(rows=1, cols=len(header))
            table.style = "Light Grid Accent 1"
            for j, text in enumerate(header):
                font(table.rows[0].cells[j].paragraphs[0].add_run(text), 9.5, True)
            for row in rows:
                cells = table.add_row().cells
                for j, text in enumerate(row[:len(header)]):
                    font(cells[j].paragraphs[0].add_run(text), 9)
            continue
        p = doc.add_paragraph()
        if line.startswith("# "):
            font(p.add_run(line[2:]), 20, True)
        elif line.startswith("## "):
            font(p.add_run(line[3:]), 15, True)
        elif line.startswith("### "):
            font(p.add_run(line[4:]), 12, True)
        elif line.startswith("- "):
            font(p.add_run("· " + line[2:]), 10.5)
        elif line.startswith("> "):
            font(p.add_run(line[2:]), 9.5)
        else:
            font(p.add_run(line.replace("**", "").replace("`", "")), 10.5)
        i += 1
    doc.save(dest)


def copy(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def main() -> None:
    if STAGE.exists():
        shutil.rmtree(STAGE)
    STAGE.mkdir(parents=True)

    # 1 安装包
    copy(ROOT / "文件管家_安装包.zip", STAGE / "01_安装包" / "文件管家_安装包.zip")

    # 2 作品说明文档（电子版与带封面的打印版）
    copy(DOCS / "作品说明文档.docx", STAGE / "02_作品说明文档" / "作品说明文档.docx")
    print_docx = DOCS / "韩牧宸_作品说明文档_打印版.docx"
    print_pdf = DOCS / "韩牧宸_作品说明文档_打印版.pdf"
    if print_docx.exists():
        copy(print_docx, STAGE / "02_作品说明文档" / print_docx.name)
    if print_pdf.exists():
        copy(print_pdf, STAGE / "02_作品说明文档" / print_pdf.name)

    # 3 AI 使用说明（Markdown 原件 + Word 阅读版）
    copy(DOCS / "AI使用说明.md", STAGE / "03_AI使用说明" / "AI使用说明.md")
    markdown_to_docx(DOCS / "AI使用说明.md", STAGE / "03_AI使用说明" / "AI使用说明.docx")

    # 4 演示视频与录制脚本
    video_present = VIDEO_SOURCE.exists()
    copy(DOCS / "演示视频脚本.md", STAGE / "04_演示视频" / "演示视频脚本.md")
    if video_present:
        copy(VIDEO_SOURCE, STAGE / "04_演示视频" / "韩牧宸_演示视频.mp4")
    else:
        (STAGE / "04_演示视频" / "请在这里放入本人录制的演示视频.txt").write_text(
        "当前尚未放入正式演示视频。\n"
        "请本人按脚本录制不超过 3 分钟的视频（出声、从安装开始、含失败场景），\n"
        "将 mp4 放入本目录，并把作品说明文档中的视频链接/文件名补充完整。\n",
        encoding="utf-8",
    )

    # 5 源码（排除数据库、Key、第三方依赖与缓存）
    source_dst = STAGE / "05_源码" / "file-butler-agent"
    source_dst.mkdir(parents=True)
    for name in ("app", "tools"):
        shutil.copytree(
            ROOT / name,
            source_dst / name,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
    for name in ("main.py", "README.md", ".gitignore", "推送到GitHub.bat"):
        copy(ROOT / name, source_dst / name)
    (STAGE / "05_源码" / "仓库地址.txt").write_text(
        "https://github.com/HMC-Hue/file-butler-agent\n", encoding="utf-8")

    # 6 过程证据与文档
    evidence = STAGE / "06_过程证据"
    evidence.mkdir()
    for name in ("ITERATIONS.md", "设计一页纸.md", "提交前自检表.md", "代码讲解材料.md", "测试记录.md"):
        copy(DOCS / name, evidence / name)
    shutil.copytree(DOCS / "shots_final", evidence / "界面截图")

    if video_present:
        status = (
            "已包含本人演示视频：04_演示视频/韩牧宸_演示视频.mp4。\n"
            "注意：原片时长 4 分 11 秒，课程要求 3 分钟以内，提交前请自行确认是否修剪。\n"
            "建议再在另一台 Windows 电脑安装验证一次。\n"
        )
    else:
        status = (
            "待本人完成：\n"
            "1. 在应用设置中配置 DeepSeek API Key，点击测试连接，并完成一次真实 AI 规划；\n"
            "2. 按 04_演示视频 中的脚本本人出声录制视频（≤3 分钟），放入该目录；\n"
            "3. 补写作品说明文档中的视频文件名或链接；\n"
            "4. 建议再在另一台 Windows 电脑安装验证一次。\n"
        )
    (STAGE / "读我_提交前必看.txt").write_text(
        "文件管家 · 个人标志性成果提交包\n\n"
        "已完成：安装包、源码与 GitHub 提交记录、AI 使用说明、作品说明文档、三轮迭代及测试证据。\n"
        + status,
        encoding="utf-8",
    )

    DESKTOP.mkdir(parents=True, exist_ok=True)
    if OUT_ZIP.exists():
        OUT_ZIP.unlink()
    with zipfile.ZipFile(OUT_ZIP, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for file in STAGE.rglob("*"):
            if file.is_file():
                arcname = Path("韩牧宸（标志性成果）") / file.relative_to(STAGE)
                zf.write(file, arcname)
    print(f"已生成：{OUT_ZIP}")
    print(f"大小：{OUT_ZIP.stat().st_size / 1024 / 1024:.1f} MB")


if __name__ == "__main__":
    main()
