"""文件索引页：查看、搜索已索引的文件。"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import ttk

from .theme import C, F, S, SIZE_BODY, SIZE_H1, SIZE_H2, SIZE_SMALL, SIZE_TINY
from .widgets import Button, EmptyState, Input, SectionTitle
from .. import scanner


class FilesPage(tk.Frame):
    COLUMNS = ("name", "category", "tags", "size", "modified", "path")

    def __init__(self, master, app):
        super().__init__(master, bg=C.bg)
        self.app = app
        self.db = app.db
        self._rows: list[dict] = []
        self._build()

    def on_show(self) -> None:
        self._load()

    def _build(self) -> None:
        wrap = tk.Frame(self, bg=C.bg)
        wrap.pack(fill="both", expand=True, padx=S.xl, pady=S.xl)

        head = tk.Frame(wrap, bg=C.bg)
        head.pack(fill="x")
        SectionTitle(head, "文件索引", "已扫描的文件都在这里，可搜索、可定位。").pack(side="left")
        Button(head, "重新扫描", self._rescan, kind="ghost").pack(side="right", pady=6)

        bar = tk.Frame(wrap, bg=C.bg)
        bar.pack(fill="x", pady=(S.lg, S.sm))
        self.search = Input(bar, "搜索文件名或路径", width=280)
        self.search.pack(side="left")
        self.search.entry.bind("<KeyRelease>", lambda e: self._filter())
        self.count_label = tk.Label(bar, text="", bg=C.bg, fg=C.text_muted,
                                    font=(F.name(), SIZE_SMALL))
        self.count_label.pack(side="left", padx=S.md)

        # 标签筛选
        tk.Label(bar, text="标签:", bg=C.bg, fg=C.text_soft,
                 font=(F.name(), SIZE_SMALL)).pack(side="left", padx=(S.md, 4))
        self.tag_var = tk.StringVar(value="全部")
        self.tag_menu = ttk.Combobox(bar, textvariable=self.tag_var, width=10,
                                     state="readonly", font=(F.name(), SIZE_SMALL))
        self.tag_menu.pack(side="left")
        self.tag_menu.bind("<<ComboboxSelected>>", lambda e: self._filter())
        Button(bar, "打标签", self._tag_selected, kind="subtle", height=32).pack(side="left", padx=S.sm)

        # 主区域：左侧文件列表 + 右侧预览面板
        main = tk.Frame(wrap, bg=C.bg)
        main.pack(fill="both", expand=True)
        main.grid_columnconfigure(0, weight=3, uniform="x")
        main.grid_columnconfigure(1, weight=2, uniform="x")
        main.grid_rowconfigure(0, weight=1)

        table_wrap = tk.Frame(main, bg=C.surface, highlightbackground=C.border,
                              highlightthickness=1)
        table_wrap.grid(row=0, column=0, sticky="nsew", padx=(0, S.md))

        self.tree = ttk.Treeview(table_wrap, columns=self.COLUMNS, show="headings",
                                 selectmode="browse")
        titles = {"name": "文件名", "category": "分类", "tags": "标签", "size": "大小",
                  "modified": "修改时间", "path": "所在目录"}
        widths = {"name": 200, "category": 70, "tags": 100, "size": 80, "modified": 110, "path": 300}
        for col in self.COLUMNS:
            self.tree.heading(col, text=titles[col])
            self.tree.column(col, width=widths[col],
                             anchor="w" if col in ("name", "path") else "center")
        bar2 = ttk.Scrollbar(table_wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=bar2.set)
        self.tree.pack(side="left", fill="both", expand=True)
        bar2.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", self._open_location)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        self.empty = EmptyState(table_wrap, "还没有文件数据",
                                "先在「设置」里添加文件夹，再回这里扫描。",
                                glyph="▤")

        # 右侧预览面板
        preview = tk.Frame(main, bg=C.surface, highlightbackground=C.border,
                           highlightthickness=1)
        preview.grid(row=0, column=1, sticky="nsew")
        self.preview_title = tk.Label(preview, text="文件预览", bg=C.surface, fg=C.text,
                                      font=(F.name(), SIZE_H2, "bold"), anchor="w")
        self.preview_title.pack(fill="x", padx=S.md, pady=(S.md, 4))
        self.preview_info = tk.Label(preview, text="选中左侧文件查看内容", bg=C.surface,
                                     fg=C.text_muted, font=(F.name(), SIZE_SMALL), anchor="w")
        self.preview_info.pack(fill="x", padx=S.md)
        self.preview_text = tk.Text(preview, bg=C.surface_alt, fg=C.text,
                                    font=(F.name(), SIZE_SMALL), wrap="word",
                                    bd=0, highlightthickness=0, state="disabled",
                                    padx=S.md, pady=S.md)
        self.preview_text.pack(fill="both", expand=True, padx=S.md, pady=(S.sm, S.md))

    def _load(self) -> None:
        self._rows = self.db.list_files(limit=2000)
        self._roots = self.db.root_paths()
        self.db.seed_default_tags()
        # 加载标签筛选选项
        tags = self.db.list_tags()
        self.tag_menu["values"] = ["全部"] + [t["name"] for t in tags]
        self._filter()

    def _rel_dir(self, path: str) -> str:
        """显示相对授权目录的短路径，例如「下载」「资料\\课件」。"""
        folder = os.path.dirname(path)
        for root in getattr(self, "_roots", []):
            try:
                rel = os.path.relpath(folder, root)
            except ValueError:
                continue
            return "（根目录）" if rel == "." else rel
        return folder

    def _filter(self) -> None:
        keyword = self.search.get().strip().lower()
        tag_filter = self.tag_var.get()
        rows = self._rows
        if keyword:
            rows = [r for r in rows
                    if keyword in r["name"].lower() or keyword in r["path"].lower()
                    or keyword in (r["category"] or "").lower()]
        # 按标签筛选
        if tag_filter and tag_filter != "全部":
            tag_rows = self.db.query("SELECT id FROM tags WHERE name=?", (tag_filter,))
            if tag_rows:
                tag_id = tag_rows[0]["id"]
                tagged_paths = set(self.db.files_by_tag(tag_id))
                rows = [r for r in rows if r["path"] in tagged_paths]
        self.tree.delete(*self.tree.get_children())
        for r in rows:
            tags = self.db.file_tags(r["path"])
            tag_names = ",".join(t["name"] for t in tags) if tags else ""
            self.tree.insert("", "end", values=(
                r["name"], r["category"], tag_names, scanner.human_size(r["size"]),
                scanner.time.strftime("%Y-%m-%d %H:%M", scanner.time.localtime(r["mtime"])),
                self._rel_dir(r["path"]),
            ))
        total = len(rows)
        self.count_label.configure(
            text=f"共 {total} 个文件" if not keyword else f"匹配 {total} 个，共 {len(self._rows)} 个")
        if not rows:
            self.tree.pack_forget()
            self.empty.pack(fill="both", expand=True)
            hint = "没有找到相关内容，换个关键词试试。" if keyword else \
                "先在「设置」里添加文件夹，再回这里扫描。"
            self.empty.destroy()
            self.empty = EmptyState(self.tree.master, "没有可显示的文件", hint, glyph="▤")
            self.empty.pack(fill="both", expand=True)
        else:
            self.empty.pack_forget()
            self.tree.pack(side="left", fill="both", expand=True)

    def _open_location(self, _event) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        values = self.tree.item(sel[0], "values")
        folder = values[4]
        try:
            if sys.platform == "win32":
                os.startfile(folder)  # noqa: S606
            else:
                subprocess.Popen(["xdg-open", folder])  # noqa: S603,S607
        except Exception as exc:  # noqa: BLE001
            self.app.toast_msg(f"打不开这个目录：{exc}", "danger")

    def _on_select(self, _event) -> None:
        """选中文件后在右侧显示预览。"""
        sel = self.tree.selection()
        if not sel:
            return
        values = self.tree.item(sel[0], "values")
        name = values[0]
        # 从 _rows 里找到完整路径
        full_path = None
        for r in self._rows:
            if r["name"] == name:
                full_path = r["path"]
                break
        if not full_path or not os.path.exists(full_path):
            self._show_preview("文件不存在", "")
            return
        self.preview_title.configure(text=name)
        self.preview_info.configure(text=f"{values[1]} · {values[2]} · {values[3]}")
        # 只预览文本类文件
        text_exts = {"txt", "md", "py", "js", "ts", "html", "css", "json", "csv",
                     "xml", "yml", "yaml", "ini", "cfg", "log", "java", "c", "cpp", "h"}
        ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
        if ext not in text_exts:
            self._show_preview("", "（该类型暂不支持预览，双击可打开所在目录）")
            return
        try:
            with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
                content = f.read(4000)
            self._show_preview("", content)
        except Exception as exc:  # noqa: BLE001
            self._show_preview("", f"读取失败：{exc}")

    def _show_preview(self, title: str, content: str) -> None:
        self.preview_text.configure(state="normal")
        self.preview_text.delete("1.0", "end")
        self.preview_text.insert("1.0", content)
        self.preview_text.configure(state="disabled")
        if title:
            self.preview_title.configure(text=title)

    def _tag_selected(self) -> None:
        """给选中的文件打标签。"""
        sel = self.tree.selection()
        if not sel:
            self.app.toast_msg("先选中一个文件", "warning")
            return
        values = self.tree.item(sel[0], "values")
        name = values[0]
        full_path = None
        for r in self._rows:
            if r["name"] == name:
                full_path = r["path"]
                break
        if not full_path:
            return
        # 弹出标签选择
        tags = self.db.list_tags()
        if not tags:
            self.app.toast_msg("还没有标签，请先创建", "warning")
            return
        from tkinter import simpledialog
        choices = [t["name"] for t in tags]
        choice = simpledialog.askstring("打标签", f"给「{name}」选择标签：\n" + "、".join(choices))
        if not choice:
            return
        tag = next((t for t in tags if t["name"] == choice.strip()), None)
        if tag:
            self.db.tag_file(full_path, tag["id"])
            self.app.toast_msg(f"已给 {name} 打上「{choice}」标签", "success")
            self._filter()
        else:
            self.app.toast_msg("标签不存在", "danger")

    def _rescan(self) -> None:
        if not self.db.list_roots(only_enabled=True):
            self.app.toast_msg("还没有添加文件夹。", "warning")
            self.app.show("settings")
            return
        self.app.toast_msg("正在扫描…", "neutral")

        def work():
            try:
                result = scanner.rescan(self.db)
                self.app.root.after(0, lambda: (
                    self.app.toast_msg(f"扫描完成，共 {result['files']} 个文件", "success"),
                    self._load()))
            except Exception as exc:  # noqa: BLE001
                self.app.root.after(0, lambda: self.app.toast_msg(
                    f"扫描失败：{exc}", "danger"))

        threading.Thread(target=work, daemon=True).start()
