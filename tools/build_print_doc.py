"""填写老师提供的封面，并与作品说明文档合并成打印版。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "vendor"))

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt
from docx.text.paragraph import Paragraph
from docxcompose.composer import Composer

COVER_SOURCE = Path.home() / "Desktop" / "《数智编程技术基础及应用》个人标志性成果作品说明文档封面.docx"
COVER_FILLED = ROOT / "docs" / "作品说明文档封面_已填写.docx"
MAIN_DOC = ROOT / "docs" / "作品说明文档.docx"
OUTPUT = ROOT / "docs" / "韩牧宸_作品说明文档_打印版.docx"

VALUES = [
    "文件管家 · 桌面文件整理助手",
    "韩牧宸",
    "数字经济2502",
    "1025007529",
]
DATE_TEXT = "2026年12月27日"


def fill_value(cell, text: str) -> None:
    p_element = cell.find(qn("w:p"))
    paragraph = Paragraph(p_element, cell)
    # 保留原单元格格式，只写入值，不覆盖整个段落。
    for run in paragraph.runs:
        run.text = ""
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(text)
    run.font.name = "微软雅黑"
    run.font.size = Pt(12)
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "微软雅黑")


def main() -> None:
    if not COVER_SOURCE.exists():
        raise FileNotFoundError(COVER_SOURCE)
    if not MAIN_DOC.exists():
        raise FileNotFoundError(MAIN_DOC)

    cover = Document(COVER_SOURCE)
    tables = cover.element.body.findall(".//" + qn("w:tbl"))
    if len(tables) != 1:
        raise RuntimeError(f"封面表格数量异常：{len(tables)}")
    rows = tables[0].findall(qn("w:tr"))
    if len(rows) != 4:
        raise RuntimeError(f"封面表格行数异常：{len(rows)}")
    for row, value in zip(rows, VALUES):
        cells = row.findall(qn("w:tc"))
        fill_value(cells[1], value)

    for paragraph in cover.paragraphs:
        if paragraph.text.strip().startswith("2026年") and paragraph.runs:
            paragraph.runs[0].text = DATE_TEXT
            for run in paragraph.runs[1:]:
                run.text = ""

    cover.save(COVER_FILLED)

    # 以已填写封面为首页，追加完整说明书；图片关系由 docxcompose 处理。
    printable = Document(COVER_FILLED)
    printable.add_page_break()
    composer = Composer(printable)
    composer.append(Document(MAIN_DOC))
    composer.save(OUTPUT)
    print(f"封面已填写：{COVER_FILLED}")
    print(f"打印版已生成：{OUTPUT}")


if __name__ == "__main__":
    main()
