"""示例文件夹：第一次使用就能直接演示，不必拿真实资料冒险。"""
from __future__ import annotations

import time
from pathlib import Path

from . import paths

DEMO_FILES: list[tuple[str, str]] = [
    # (相对路径, 内容)
    ("下载/高等数学_第三章_导数.pdf", "%PDF-1.4 模拟课件：导数与微分\n"),
    ("下载/高等数学_第三章_导数 (1).pdf", "%PDF-1.4 模拟课件：导数与微分\n"),
    ("下载/高等数学_第三章_导数.pdf.bak", "%PDF-1.4 模拟课件：导数与微分\n"),
    ("资料/数据结构_实验二_链表.docx", "模拟实验报告：单链表的实现与测试\n"),
    ("资料/数据结构_实验二_链表-最终版.docx", "模拟实验报告：单链表的实现与测试\n"),
    ("资料/英语四级高频词汇.pptx", "模拟演示：四级高频词汇 300 个\n"),
    ("资料/计算机网络_第五章笔记.md", "# 传输层\n\nTCP 三次握手、四次挥手、拥塞控制。\n"),
    ("资料/操作系统_进程调度.md", "# 进程调度\n\n先来先服务、短作业优先、时间片轮转。\n"),
    ("桌面/课程表截图.png", "PNG 模拟图片\n"),
    ("桌面/微信图片_20250312.jpg", "JPG 模拟图片\n"),
    ("桌面/临时记录.txt", "1. 周三交实验报告\n2. 周五英语小测\n"),
    ("桌面/新建文本文档.txt", "未命名\n"),
    ("音乐/会议录音_0310.mp3", "MP3 模拟音频\n"),
    ("视频/课程回放_第5讲.mp4", "MP4 模拟视频\n"),
    ("压缩包/课件合集.zip", "ZIP 模拟压缩包\n"),
    ("压缩包/课件合集 (1).zip", "ZIP 模拟压缩包\n"),
    ("代码/homework.py", "print('hello')\n"),
    ("代码/index.html", "<!doctype html><title>作业</title>\n"),
    ("文档/实习简历_v3.docx", "模拟简历\n"),
    ("文档/实习简历_v2.docx", "模拟简历旧版\n"),
]


def create_demo_folder(base: Path | None = None) -> Path:
    """创建（或重置）示例文件夹并返回路径。"""
    root = Path(base) if base else (paths.DATA_DIR / "示例文件夹")
    root.mkdir(parents=True, exist_ok=True)
    for rel, content in DEMO_FILES:
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            target.write_text(content, encoding="utf-8")
    # 让文件时间错开，便于演示"按时间排序/只留最新"
    now = time.time()
    for i, (rel, _) in enumerate(DEMO_FILES):
        try:
            stamp = now - i * 86400 * 1.7
            import os
            os.utime(root / rel, (stamp, stamp))
        except OSError:
            pass
    return root
