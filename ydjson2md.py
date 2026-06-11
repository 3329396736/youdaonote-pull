#!/usr/bin/env python3
"""有道云笔记 新版 JSON 格式 -> Markdown 完整转换器。
正确处理：段落、有序/无序嵌套列表、图片(下载到本地)、待办、引用、代码、表格(布局表转小节)。
"""
import json, os, re, hashlib

def runs_text(node):
    s = ""
    for r in node.get("7", []) or []:
        if isinstance(r, dict):
            s += r.get("8", "") or ""
    return s

def is_table(n):
    m = n.get("4")
    return isinstance(m, dict) and "cw" in m

def download_image(url, images_dir, session):
    """下载图片，返回相对路径 images/xxx.ext"""
    os.makedirs(images_dir, exist_ok=True)
    key = url.rsplit("/", 1)[-1]
    # 已下载则复用
    for f in os.listdir(images_dir):
        if f.startswith(key):
            return "images/" + f
    try:
        r = session.get(url, timeout=30)
        data = r.content
    except Exception:
        return url  # 失败则保留原链接
    ct = r.headers.get("Content-Type", "")
    ext = {"image/jpeg": ".jpg", "image/png": ".png", "image/gif": ".gif",
           "image/webp": ".webp", "image/bmp": ".bmp"}.get(ct.split(";")[0].strip(), "")
    if not ext:
        if data[:3] == b"\xff\xd8\xff": ext = ".jpg"
        elif data[:8] == b"\x89PNG\r\n\x1a\n": ext = ".png"
        elif data[:6] in (b"GIF87a", b"GIF89a"): ext = ".gif"
        else: ext = ".png"
    fname = key + ext
    with open(os.path.join(images_dir, fname), "wb") as f:
        f.write(data)
    return "images/" + fname

class Converter:
    def __init__(self, images_dir, session):
        self.images_dir = images_dir
        self.session = session

    def render_blocks(self, blocks, indent=0):
        """把一串块渲染成 markdown 行列表，列表/图片前后补空行"""
        out = []
        prev_kind = None
        def kind_of(n):
            if n.get("6") == "l": return "list"
            if n.get("6") == "im": return "image"
            if is_table(n): return "table"
            return "para"
        for n in blocks or []:
            k = kind_of(n)
            # 列表/图片/表格 与前面其它内容之间留空行
            if out and k in ("list", "image", "table") and prev_kind not in (k, None):
                if out[-1].strip() != "": out.append("")
            if out and prev_kind in ("list", "image", "table") and k != prev_kind:
                if out[-1].strip() != "": out.append("")
            out.extend(self.render_node(n, indent))
            prev_kind = k
        return out

    def render_node(self, n, indent=0):
        tag = n.get("6")
        # 图片
        if tag == "im":
            u = n.get("4", {}).get("u", "")
            if u:
                rel = download_image(u, self.images_dir, self.session)
                return ["![](%s)" % rel]
            return []
        # 表格
        if is_table(n):
            return self.render_table(n)
        # 列表项
        if tag == "l":
            meta = n.get("4", {})
            lt = meta.get("lt", "unordered")
            ll = meta.get("ll", 1) or 1
            marker = "1. " if lt == "ordered" else "- "
            pad = "    " * (ll - 1)
            # 列表项内部内容（通常一个段落，也可能含图片）
            inner = self.render_blocks(n.get("5", []), 0)
            inner = [x for x in inner if x.strip() != ""]
            if not inner:
                return []
            first = pad + marker + inner[0]
            rest = [pad + "    " + x for x in inner[1:]]
            return [first] + rest
        # 待办
        if tag == "todo":
            return ["- [ ] " + runs_text(n)]
        # 引用
        if tag == "quote":
            return ["> " + runs_text(n)]
        # 文本段落：type "2" 或含 "7"
        txt = runs_text(n)
        if "7" in n or n.get("2") == "2":
            return [txt] if txt else [""]
        # 容器：递归
        if "5" in n:
            return self.render_blocks(n["5"], indent)
        return []

    def cell_blocks(self, cell):
        """单元格 -> markdown 行列表"""
        lines = self.render_blocks(cell.get("5", []), 0)
        # 去掉首尾空行
        while lines and lines[0].strip() == "": lines.pop(0)
        while lines and lines[-1].strip() == "": lines.pop()
        return lines

    def cell_inline(self, cell):
        """把单元格(可含列表/图片/多段)序列化成可放进 GFM 单元格的单行(用 <br> 连接)"""
        parts = []
        counters = {}  # 有序列表各层级计数
        def emit_text(t):
            if t.strip():
                parts.append(t.strip())
        def subtext(node):
            s = runs_text(node)
            for c in node.get("5", []) or []:
                s += subtext(c)
            return s
        def walk(blocks):
            for n in blocks or []:
                tag = n.get("6")
                if tag == "im":
                    u = n.get("4", {}).get("u", "")
                    if u:
                        rel = download_image(u, self.images_dir, self.session)
                        w = n.get("4", {}).get("w")
                        wattr = ' width="%d"' % min(int(w), 600) if w else ""
                        parts.append('<img src="%s"%s>' % (rel, wattr))
                    counters.clear()
                elif tag == "l":
                    meta = n.get("4", {})
                    lt = meta.get("lt", "unordered"); ll = meta.get("ll", 1) or 1
                    indent = "&emsp;" * (ll - 1)
                    if lt == "ordered":
                        counters[ll] = counters.get(ll, 0) + 1
                        for k in list(counters):
                            if k > ll: counters[k] = 0
                        marker = "%d. " % counters[ll]
                    else:
                        marker = "• "
                    emit_text(indent + marker + subtext(n))
                elif self.is_table_node(n):
                    pass  # 嵌套表格极少见，跳过
                else:
                    t = runs_text(n)
                    if t.strip():
                        counters.clear()
                        emit_text(t)
                    # 递归容器
                    if "7" not in n and n.get("5"):
                        walk(n["5"])
        walk(cell.get("5", []))
        s = "<br>".join(parts)
        return s.replace("|", "\\|")

    def is_table_node(self, n):
        return is_table(n)

    def render_table(self, tnode):
        rows = [r for r in tnode.get("5", []) if r.get("6") == "tr"]
        grid = []  # 每行 -> 每格内联字符串
        for r in rows:
            cells = [c for c in r.get("5", []) if c.get("6") == "tc"]
            grid.append([self.cell_inline(c) for c in cells])
        if not grid:
            return []
        ncol = max(len(row) for row in grid)
        def fmt(row):
            cells = list(row) + [""] * (ncol - len(row))
            return "| " + " | ".join(cells) + " |"
        md = [""]
        md.append(fmt(grid[0]))
        md.append("| " + " | ".join(["---"] * ncol) + " |")
        for row in grid[1:]:
            md.append(fmt(row))
        md.append("")
        return md

    def convert(self, note_json):
        title = note_json.get("title", "")
        lines = []
        if title:
            lines += ["# " + title, ""]
        lines += self.render_blocks(note_json.get("5", []), 0)
        # 压缩多余空行
        text = "\n".join(lines)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip() + "\n"


def convert_note(note_json, images_dir, session):
    return Converter(images_dir, session).convert(note_json)


if __name__ == "__main__":
    # 用法: python ydjson2md.py <note_id> <输出.md>
    import sys
    from ydapi import YoudaoNoteApi
    note_id, out_md = sys.argv[1], sys.argv[2]
    api = YoudaoNoteApi()
    err = api.login()
    if err:
        print(err); sys.exit(1)
    data = json.loads(api.get_file(note_id).decode("utf-8"))
    os.makedirs(os.path.dirname(out_md) or ".", exist_ok=True)
    images_dir = os.path.join(os.path.dirname(out_md), "images")
    md = convert_note(data, images_dir, api.session)
    with open(out_md, "w", encoding="utf-8") as f:
        f.write(md)
    print("已生成:", out_md, "(%d 字符)" % len(md))
