"""生成《作品说明文档》Word 版（十板块齐全，内嵌截图）。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn

EAST = "微软雅黑"
PRIMARY = RGBColor(0x25, 0x63, 0xEB)
TEXT = RGBColor(0x10, 0x18, 0x28)
SOFT = RGBColor(0x47, 0x54, 0x67)
SHOTS = ROOT / "docs" / "shots_final"


def set_font(run, size=10.5, bold=False, color=TEXT, east=EAST):
    run.font.name = "Calibri"
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    r = run._element.rPr
    rfonts = r.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = r.makeelement(qn("w:rFonts"), {})
        r.append(rfonts)
    rfonts.set(qn("w:eastAsia"), east)


def para(doc, text, size=10.5, bold=False, color=TEXT, space_after=6, align=None):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(space_after)
    if align:
        p.alignment = align
    set_font(p.add_run(text), size, bold, color)
    return p


def h1(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(6)
    set_font(p.add_run(text), 15, True, PRIMARY)
    return p


def h2(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(4)
    set_font(p.add_run(text), 12, True, TEXT)
    return p


def bullet(doc, text, size=10.5):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.left_indent = Inches(0.2)
    set_font(p.add_run("· " + text), size, False, SOFT)
    return p


def table(doc, headers, rows, widths=None):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Light Grid Accent 1"
    for i, htext in enumerate(headers):
        cell = t.rows[0].cells[i]
        cell.text = ""
        set_font(cell.paragraphs[0].add_run(htext), 10, True)
    for row in rows:
        cells = t.add_row().cells
        for i, val in enumerate(row):
            cells[i].text = ""
            set_font(cells[i].paragraphs[0].add_run(str(val)), 9.5)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def shot(doc, name, caption, width=6.2):
    path = SHOTS / name
    if path.exists():
        doc.add_picture(str(path), width=Inches(width))
        last = doc.paragraphs[-1]
        last.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para(doc, caption, 9, False, SOFT, 8, WD_ALIGN_PARAGRAPH.CENTER)


def main():
    doc = Document()
    # 默认样式中文字体
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), EAST)

    # 封面
    para(doc, "《数智编程技术基础及应用》", 12, False, SOFT, 4, WD_ALIGN_PARAGRAPH.CENTER)
    para(doc, "个人标志性成果 · 作品说明文档", 22, True, TEXT, 8, WD_ALIGN_PARAGRAPH.CENTER)
    para(doc, "文件管家 · 桌面文件整理助手", 16, True, PRIMARY, 4, WD_ALIGN_PARAGRAPH.CENTER)
    para(doc, "用一句话让 AI 帮你把乱掉的文件整理清楚：先勘察、再给方案、确认后执行、可撤销。",
         10.5, False, SOFT, 12, WD_ALIGN_PARAGRAPH.CENTER)
    para(doc, "姓名：韩牧宸　　形态：Windows 桌面应用　　版本：v1.1", 10.5, False, SOFT, 4,
         WD_ALIGN_PARAGRAPH.CENTER)
    para(doc, "GitHub：https://github.com/HMC-Hue/file-butler-agent　　演示视频：韩牧宸_演示视频.mp4", 10, False, SOFT, 12,
         WD_ALIGN_PARAGRAPH.CENTER)

    # 1 问题与用户
    h1(doc, "一、问题与用户")
    para(doc, "给谁用：每周下载大量课件、实验报告、截图，把「下载 / 桌面 / 资料」堆成几百个文件的大学生，以及同样被文件淹没的办公人群。")
    para(doc, "解决什么麻烦：① 想找上周某门课的课件翻不到；② 想清理又怕删错；③ 手动建文件夹、一个个拖，一次整理要十几分钟还容易乱、容易被打断。")
    para(doc, "现在怎么凑合：手动建夹拖拽（慢、易乱）、系统搜索（只找不整理）、干脆不整理（越堆越多）。")
    h2(doc, "用户故事")
    bullet(doc, "作为学生，我说「把课件按课程归档，重复的只留最新版」，AI 列出计划，我确认后文件自动归位。")
    bullet(doc, "作为怕删错的人，我看到「删除 = 移入回收站」，放心执行，事后还能一键撤销。")
    bullet(doc, "作为断网的人，我用「离线规则整理」按类型归档，界面明确提示而不是崩溃。")

    # 2 设计内容
    h1(doc, "二、设计内容（八项）")
    h2(doc, "2.1 需求说明")
    para(doc, "见「一、问题与用户」与上方三个用户故事。需求落到具体的人与具体的麻烦时刻，而非空泛的「提高效率」。")
    h2(doc, "2.2 范围界定（做 / 不做）")
    table(doc, ["做", "不做"], [
        ["扫描索引、AI 规划、计划确认", "文件夹的移动 / 删除"],
        ["建夹 / 移动 / 重命名 / 回收站", "跨盘符批量迁移、云同步"],
        ["撤销、统计图表、设置、示例数据", "多用户、图像 / 语音识别"],
    ])
    h2(doc, "2.3 功能结构")
    para(doc, "五个模块：① 概览与扫描 ② AI 整理（核心）③ 文件索引（搜索、标签、预览）④ 操作历史 ⑤ 设置。模块间通过 SQLite 共享数据：扫描写入 files，AI 读取 files 生成 tasks/task_steps，执行写入 operations，历史读取 operations 撤销；标签和文件标签关联用于分类检索。")
    h2(doc, "2.4 界面与导航")
    para(doc, "左侧导航按「整理 / 数据 / 系统」分组，切换 5 个主界面；视觉规范集中在 app/ui/theme.py：大字号微软雅黑、统一间距与圆角、浅色/深色双主题，左上角太阳/月亮按钮即时切换。空状态与错误提示位置见下表。")
    table(doc, ["界面", "空状态", "错误提示"], [
        ["概览", "无文件→引导添加文件夹", "扫描失败提示"],
        ["AI 整理", "无计划→引导输入", "未配 Key / 断网 / 规划失败"],
        ["文件索引", "无数据 / 搜索无结果", "扫描失败"],
        ["操作历史", "无批次→引导整理", "撤销失败逐条提示"],
        ["设置", "无授权目录→引导添加", "Key 无效 / 连接失败"],
    ])
    h2(doc, "2.5 数据设计（9 张表）")
    table(doc, ["表", "主要字段", "作用"], [
        ["settings", "key, value", "API Key / 模型 / 开关"],
        ["scan_roots", "path, enabled", "授权目录白名单"],
        ["files", "path, size, category, content_hash", "文件索引与去重"],
        ["tasks", "instruction, status, summary", "每次整理指令"],
        ["task_steps", "tool, args_json, status", "计划步骤与结果"],
        ["operations", "op_type, src, dst, status", "实际操作（撤销依据）"],
        ["archive_rules", "ext, category", "扩展名→分类映射"],
        ["tags", "name, color", "标签名称与颜色"],
        ["file_tags", "file_path, tag_id", "文件与标签的多对多关联"],
    ])
    h2(doc, "2.6 AI 流程设计")
    para(doc, "核心环节 = 理解指令并生成整理计划。模型 = DeepSeek deepseek-chat（function calling）。")
    para(doc, "流程：用户指令 → 代码注入授权目录+文件清单 → 模型调用只读工具(list_files/find_duplicates/get_stats)勘察 → 模型 submit_plan 提交步骤数组 → 代码校验并渲染 → 用户确认 → 执行器逐步执行 → 写操作日志。")
    para(doc, "提示词策略：system 明确「先勘察再规划、删除一律回收站、越界不重试、含糊选保守、≤6 次工具调用后必须提交」；user 提供指令+目录+清单。失败处理：按错误类型给人话提示+保留输入+可重试+离线规则兜底。")
    h2(doc, "2.7 技术选型")
    table(doc, ["项", "选择", "理由 / 备选"], [
        ["界面", "tkinter（标准库）", "零依赖、稳；备选 pywebview 因 .NET 不兼容放弃"],
        ["数据库", "SQLite（标准库）", "本地持久化、满足≥3表"],
        ["AI", "DeepSeek chat + function calling", "中文好、便宜、支持工具调用"],
        ["网络", "urllib（标准库）", "不引第三方"],
        ["打包", "PyInstaller + 安装脚本", "生成 exe 与安装程序"],
    ])
    h2(doc, "2.8 迭代计划")
    para(doc, "v0.1 本地闭环+骨架；v0.2 AI 接入+可用性修正；v0.3 可读性+图表+打包+文档。详见「八、迭代过程」。")

    # 3 方案与功能
    h1(doc, "三、方案与功能（附界面截图）")
    para(doc, "最终做成一个可安装的 Windows 桌面应用，五个模块全部可用，支持文件标签、文本预览、深浅主题即时切换，无假按钮、无占位页。")
    shot(doc, "01_overview.png", "图1 概览：指标卡 + 分类环形图 + 扩展名条形图 + 最近整理")
    shot(doc, "02_agent_plan.png", "图2 AI 整理：一句话指令 → 计划步骤列表（可逐条勾选）→ 确认执行")
    shot(doc, "03_agent_result.png", "图3 执行结果：逐步成功/失败回显 + 批次号 + 去撤销")
    shot(doc, "04_files.png", "图4 文件索引：搜索 / 标签筛选 / 文本预览 / 双击定位")
    shot(doc, "05_history.png", "图5 操作历史：批次留痕 + 一键撤销")
    shot(doc, "06_settings.png", "图6 设置：API Key / 模型 / 授权目录 / 回收站 / 示例文件夹")
    shot(doc, "07_dark.png", "图7 深色主题：左上角按钮即时切换，无需重启")

    # 4 安装与运行
    h1(doc, "四、安装与运行")
    para(doc, "支持环境：Windows 10 / 11（64 位）。使用打包版无需安装 Python。")
    bullet(doc, "安装：解压「文件管家_安装包.zip」→ 双击「安装.bat」→ 自动安装到用户目录并创建桌面/开始菜单快捷方式。")
    bullet(doc, "首次：设置→填 DeepSeek API Key→载入示例文件夹→概览→重新扫描。")
    bullet(doc, "主线：AI 整理→输入指令→让 AI 规划→检查→执行→（可选）历史→撤销。")
    bullet(doc, "输出位置：默认保存在原目录；在设置中开启桌面输出后，统一保存到「桌面/文件管家整理结果」，结果页可一键打开。")
    para(doc, "已知限制：仅 Windows；单次扫描上限 3000 文件/6 层；AI 依赖网络，断网用规则模式；不处理文件夹移动/删除。")

    # 5 源码与视频
    h1(doc, "五、源码与视频")
    para(doc, "GitHub 仓库：https://github.com/HMC-Hue/file-butler-agent（含三轮迭代提交：v0.1 本地闭环 / v0.2 AI 接入 / v0.3 可读性与打包）")
    para(doc, "演示视频：04_演示视频/韩牧宸_演示视频.mp4（本人录制并出声讲解；原片时长 4 分 11 秒）")

    # 6 工具说明
    h1(doc, "六、工具说明")
    table(doc, ["工具 / 技术", "用来做什么", "为什么选它"], [
        ["Python 3.12 标准库", "tkinter 界面 / sqlite3 数据 / urllib 网络", "零第三方依赖、稳定、可打包"],
        ["DeepSeek deepseek-chat", "理解指令、只读勘察、生成计划", "中文好、便宜、function calling"],
        ["PyInstaller", "打包 exe", "目录式分发、无需用户装 Python"],
        ["tools/bootstrap.py", "下载解包依赖（开发期）", "沙箱限制 pip，自写引导"],
        ["tools/smoke_test.py", "12 项链路自测", "保证闭环可靠"],
        ["tools/demo_shots.py", "生成示例数据+截图", "文档与视频证据"],
        ["Git", "三轮迭代提交留痕", "课程要求过程证据"],
    ])

    # 7 AI 使用
    h1(doc, "七、AI 使用")
    para(doc, "与《AI 使用说明》一致。代码实现大量借助 AI 编程工具生成；本人负责需求定义、方案取舍、界面审查、测试验收与关键修正决策。")
    bullet(doc, "AI 生成：数据层/扫描/执行/撤销/Agent 循环/界面控件等代码骨架。")
    bullet(doc, "本人判断与修改：选题与范围取舍；pywebview→tkinter 的路线决策；字号改像素、占位符掩码、相对路径等可用性修正；安全边界（白名单+回收站+撤销）设计；测试与验收。")
    bullet(doc, "提示词策略：见 2.6；对 AI 代码逐模块自测（smoke_test）与截图审查后才采纳。")

    # 8 迭代过程
    h1(doc, "八、迭代过程（三轮）")
    h2(doc, "迭代一 v0.1 本地闭环")
    para(doc, "改了什么：7 表数据层、扫描、执行、撤销、安全校验、界面骨架、示例数据。为什么：先保证持久化与文件安全。效果：smoke_test 12 项全过。")
    h2(doc, "迭代二 v0.2 AI 接入+可用性")
    para(doc, "改了什么：DeepSeek Agent、计划确认、错误分类、设置页、空状态。为什么：让 AI 成核心并达到设计感。依据：截图审查发现字号过大/占位符被掩码/按钮裁切→修正。效果：可读性与一致性达标。")
    h2(doc, "迭代三 v0.3 可读性+图表+打包")
    para(doc, "改了什么：相对路径、统计图表、演示脚本、打包、文档。为什么：演示一眼看懂+满足交付。依据：长路径换行嘈杂→相对路径。效果：单行清晰、回归通过。")
    para(doc, "设计与成品差异：pywebview→tkinter（.NET 不兼容）；pip→自写 bootstrap（沙箱限制）；完整路径→相对路径（可读性）。均已在迭代中写明原因。")

    # 9 完成度对照表
    h1(doc, "九、完成度对照表")
    table(doc, ["模块", "功能", "状态", "说明"], [
        ["概览", "指标卡/环形图/条形图", "已完成", "无数据时显示空状态"],
        ["概览", "重新扫描", "已完成", "后台线程+完成提示"],
        ["AI 整理", "一句话规划", "已完成", "需 API Key；失败有提示"],
        ["AI 整理", "计划确认/勾选", "已完成", "未确认不动文件"],
        ["AI 整理", "离线规则整理", "已完成", "断网兜底"],
        ["文件索引", "搜索/定位", "已完成", "无结果有空状态"],
        ["文件索引", "文本预览", "已完成", "选中文件右侧显示内容"],
        ["文件索引", "标签与筛选", "已完成", "tags/file_tags 两张关联表"],
        ["操作历史", "批次留痕", "已完成", ""],
        ["操作历史", "一键撤销", "已完成", "逆序还原"],
        ["外观", "深浅主题切换", "已完成", "左上角按钮即时切换"],
        ["输出", "桌面结果目录", "已完成", "可选保存到桌面，已测试执行与撤销"],
        ["设置", "Key/模型/目录", "已完成", "Key 仅存本机"],
        ["设置", "示例文件夹", "已完成", "冷启动自带"],
        ["打包", "exe+安装程序", "已完成", "onedir 打包+安装向导，已验证安装启动"],
        ["演示视频", "录制", "已完成", "已录制并放入总包；原片时长4分11秒"],
    ])

    # 10 复盘
    h1(doc, "十、复盘")
    para(doc, "能力变化：从「让 AI 写代码」到「先设计闭环、再让 AI 实现、用测试与截图审查验收」；理解了 Agent 控制权划分（模型决策/代码约束/用户确认）与本地数据安全设计。")
    para(doc, "仍存在的问题：仅 Windows；超大目录需分批；AI 规划质量依赖提示词与清单长度；演示视频原片时长超过课程 3 分钟要求。")
    para(doc, "下一步计划：在另一台电脑安装验证；找 3 位同学试用收集反馈；补充文件夹级操作与更细的课程归档规则。")

    out = ROOT / "docs" / "作品说明文档.docx"
    doc.save(out)
    print(f"已生成 {out}")


if __name__ == "__main__":
    main()
