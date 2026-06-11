#!/usr/bin/env python3
"""把导出 md 里的表格重建为标准 GFM：LF 换行、--- 分隔行、补齐列数不丢内容。"""
import re, sys, glob

SEP_CELL = re.compile(r'^\s*:?-+:?\s*$')

def split_cells(line):
    s = line.strip()
    if s.startswith('|'):
        s = s[1:]
    if s.endswith('|'):
        s = s[:-1]
    return [c.strip() for c in s.split('|')]

def is_sep_row(line):
    cells = split_cells(line)
    return len(cells) > 0 and all(SEP_CELL.match(c) for c in cells if c != '') and any(c for c in cells)

def rebuild_table(block):
    # 解析所有非分隔行
    rows = []          # (cells)
    sep_idx = None
    for idx, ln in enumerate(block):
        if is_sep_row(ln):
            if sep_idx is None:
                sep_idx = len(rows)   # 分隔行位于 rows 的这个位置之前
            continue                  # 丢弃原分隔行，稍后重建
        rows.append(split_cells(ln))
    if not rows:
        return block
    ncol = max(len(r) for r in rows)
    ncol = max(ncol, 1)
    # 补齐每行到 ncol（右侧补空，保证内容不丢）
    rows = [r + [''] * (ncol - len(r)) for r in rows]
    # 表头：分隔行之前的内容。若原本分隔行在第1行之后(sep_idx==1)，表头=第0行
    if sep_idx is None or sep_idx == 0:
        header = ['']*ncol          # 没有真正表头 -> 空表头
        data = rows
    else:
        header = rows[0]
        data = rows[1:]
    out = []
    out.append('| ' + ' | '.join(header) + ' |')
    out.append('| ' + ' | '.join(['---']*ncol) + ' |')
    for r in data:
        out.append('| ' + ' | '.join(r) + ' |')
    return out

def process(text):
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    lines = text.split('\n')
    out = []
    i = 0
    n = len(lines)
    changed = False
    while i < n:
        if lines[i].lstrip().startswith('|'):
            start = i
            block = []
            while i < n and lines[i].lstrip().startswith('|'):
                block.append(lines[i]); i += 1
            if len(block) >= 2:
                new_block = rebuild_table(block)
                # 表格前后保证空行
                if out and out[-1].strip() != '':
                    out.append('')
                out.extend(new_block)
                if i < n and lines[i].strip() != '':
                    out.append('')
                if new_block != block:
                    changed = True
            else:
                out.extend(block)
        else:
            out.append(lines[i]); i += 1
    return '\n'.join(out), changed

if __name__ == '__main__':
    args = sys.argv[1:]
    apply = '--apply' in args
    files = [f for f in args if f != '--apply']
    if not files:
        files = glob.glob('**/*.md', recursive=True)
    cnt = 0
    for fp in files:
        raw = open(fp, encoding='utf-8').read()
        new, changed = process(raw)
        if changed:
            cnt += 1
            if apply:
                open(fp, 'w', encoding='utf-8').write(new)
    print(f"{'已修复' if apply else '将修复'} {cnt} 个文件" + ("（试运行，未写入）" if not apply else ""))
