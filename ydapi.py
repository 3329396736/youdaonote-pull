#!/usr/bin/env python3
"""有道云笔记 个人 API 精简客户端（仅读取，用 Cookies 登录）。

接口来自 DeppWang 的逆向整理：
https://depp.wang/2020/06/11/how-to-find-the-api-of-a-website-eg-note-youdao-com/
"""
import json
import requests


class YoudaoNoteApi:
    ROOT_URL = ("https://note.youdao.com/yws/api/personal/file?"
                "method=getByPath&keyfrom=web&cstk={cstk}")
    DIR_URL = ("https://note.youdao.com/yws/api/personal/file/{dir_id}?"
               "all=true&f=true&len=1000&sort=1&isReverse=false&"
               "method=listPageByParentId&keyfrom=web&cstk={cstk}")
    FILE_URL = ("https://note.youdao.com/yws/api/personal/sync?method=download&"
                "_system=macos&_appName=ynote&_vendor=official-website&"
                "_platform=web&keyfrom=web&cstk={cstk}")

    def __init__(self, cookies_path="cookies.json"):
        self.cookies_path = cookies_path
        self.cstk = None
        self.session = requests.session()
        self.session.headers = {
            "User-Agent": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                           "AppleWebKit/537.36 (KHTML, like Gecko) "
                           "Chrome/100.0.4896.88 Safari/537.36"),
            "Accept": "*/*",
        }

    def login(self):
        """读取 cookies.json 并设置会话。返回错误信息或 None。"""
        try:
            cookies = json.load(open(self.cookies_path, encoding="utf-8"))["cookies"]
        except Exception as e:
            return "读取 cookies.json 失败: %s" % e
        for c in cookies:
            self.session.cookies.set(name=c[0], value=c[1], domain=c[2], path=c[3])
        if cookies and cookies[0][0] == "YNOTE_CSTK":
            self.cstk = cookies[0][1]
        if not self.cstk or self.cstk == "**":
            return "YNOTE_CSTK 为空，请先在 cookies.json 填入有效 Cookie"
        return None

    def root_id(self):
        data = {"path": "/", "entire": "true", "purge": "false", "cstk": self.cstk}
        r = self.session.post(self.ROOT_URL.format(cstk=self.cstk), data=data)
        return r.json()["fileEntry"]["id"]

    def list_dir(self, dir_id):
        """返回目录下条目列表，每项为 fileEntry dict。"""
        r = self.session.get(self.DIR_URL.format(dir_id=dir_id, cstk=self.cstk))
        return [e["fileEntry"] for e in r.json().get("entries", [])]

    def get_file(self, file_id):
        """按 id 下载笔记内容（bytes）。convert=true 时新版笔记返回 JSON。"""
        data = {"fileId": file_id, "version": -1, "convert": "true",
                "editorType": 1, "cstk": self.cstk}
        return self.session.post(self.FILE_URL.format(cstk=self.cstk), data=data).content
