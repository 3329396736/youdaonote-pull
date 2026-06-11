#!/usr/bin/env python3
"""遍历有道云目录树，对本地已导出、含表格的笔记重新抓取原始 JSON，
用 ydjson2md 重转（找回被 youdaonote-pull 丢弃的列表/图片等富内容），并下载缺失图片。

用法:
    python reconvert.py <导出目录>            # 试运行，只统计不写入
    python reconvert.py <导出目录> --apply     # 写入覆盖
"""
import os
import re
import json
import sys

from ydapi import YoudaoNoteApi
from ydjson2md import convert_note

args = [a for a in sys.argv[1:] if a != "--apply"]
if not args:
    print(__doc__); sys.exit(1)
EXPORT = os.path.realpath(args[0])
apply = "--apply" in sys.argv


def opt(name):
    """复刻 youdaonote-pull 的文件名清洗规则，以匹配本地路径。"""
    name = name.replace("\n", "").strip()
    name = re.sub(r"[<]", "_", name)
    name = re.sub(r'[\\/":\|\*\?#>]', "", name)
    return name


# 收集本地含表格的 md（匹配任意 GFM 分隔行 | - | / | -- | / | --- |）
SEP_LINE = re.compile(r"^\s*\|(?:\s*:?-+:?\s*\|)+\s*$", re.M)
table_files = set()
for root, _, files in os.walk(EXPORT):
    for fn in files:
        if fn.endswith(".md"):
            p = os.path.join(root, fn)
            with open(p, encoding="utf-8") as f:
                if SEP_LINE.search(f.read()):
                    table_files.add(os.path.realpath(p))
print("本地含表格 md: %d 个\n" % len(table_files))

api = YoudaoNoteApi()
err = api.login()
if err:
    print("登录失败:", err); sys.exit(1)

stats = {"reconverted": 0, "not_json": 0, "img": 0}


def walk(dir_id, local_dir):
    for fe in api.list_dir(dir_id):
        name, fid = fe["name"], fe["id"]
        if fe["dir"]:
            walk(fid, os.path.join(local_dir, opt(name)))
            continue
        md_path = os.path.join(local_dir, os.path.splitext(opt(name))[0] + ".md")
        rp = os.path.realpath(md_path)
        if rp not in table_files:
            continue
        raw = api.get_file(fid)
        try:
            data = json.loads(raw.decode("utf-8"))
            assert "5" in data
        except Exception:
            stats["not_json"] += 1
            print("  [跳过-非JSON] %s" % os.path.relpath(rp, EXPORT))
            continue
        images_dir = os.path.join(local_dir, "images")
        before = set(os.listdir(images_dir)) if os.path.isdir(images_dir) else set()
        md = convert_note(data, images_dir, api.session)
        after = set(os.listdir(images_dir)) if os.path.isdir(images_dir) else set()
        newimg = len(after - before)
        stats["img"] += newimg
        stats["reconverted"] += 1
        if apply:
            with open(md_path, "w", encoding="utf-8") as f:
                f.write(md)
        print("  [重转] %s  (+%d图)" % (os.path.relpath(rp, EXPORT), newimg))


walk(api.root_id(), EXPORT)
print("\n统计: 重转 %d 篇, 跳过(非JSON) %d 篇, 新增图片 %d 张"
      % (stats["reconverted"], stats["not_json"], stats["img"]))
print("（试运行，未写入；加 --apply 写入）" if not apply else "（已写入）")
