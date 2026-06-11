# youdaonote-pull （有道云笔记 → Markdown 转换工具集）

把**有道云笔记**完整转换为 **Markdown** 的一套脚本（转出的 Markdown 可导入思源笔记、Obsidian 等任意支持 Markdown 的工具）。

本项目是在 [DeppWang/youdaonote-pull](https://github.com/DeppWang/youdaonote-pull) 的基础上做的增强：原工具能把有道云笔记批量导出为 Markdown，但对**有道新版编辑器（JSON 格式）里的表格**处理有缺陷——表格单元格里的多级列表、图片等富内容会被截断，**每个单元格只保留第一行**。本项目新增了三个脚本来修复这一问题，让转出的 Markdown 完整无损。

> 致谢：批量导出与有道 API 的逆向整理来自 [DeppWang/youdaonote-pull](https://github.com/DeppWang/youdaonote-pull)。

---

## 解决了什么问题

有道云笔记常把「工作记录」这类内容做成**表格布局**（如 `日期 | 富文本内容`），单元格里嵌套了有序/无序列表、子项、图片。

| | 原 youdaonote-pull | 本工具修复后 |
|---|---|---|
| 表格单元格 | 只保留第一行，列表/图片全丢 | 完整保留 |
| 多级列表 | 丢失 | 还原为编号 + 缩进 |
| 单元格内图片 | 丢失 | 重新下载并以 `<img>` 内联 |
| 换行符 | CRLF，思源解析易出错 | 统一 LF |
| 合并单元格 | 列数错位、内容被截断 | 补齐列数，不丢内容 |

转换后的表格仍是标准 GFM 表格（数据表）或「单元格内 `<br>` + `<img>`」（布局表），思源导入后**表格在、内容全**。

---

## 环境要求

- Python 3.9+（依赖均为纯 Python，建议用虚拟环境）
- 依赖：`requests`

```bash
git clone https://github.com/3329396736/youdaonote-pull.git
cd youdaonote-pull
python3 -m venv venv
. venv/bin/activate            # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

---

## 使用步骤

### 第 0 步：先用 youdaonote-pull 导出全部笔记

本工具是**后处理**，需要先有一份导出。参照 [DeppWang/youdaonote-pull](https://github.com/DeppWang/youdaonote-pull) 把笔记导出到本地（例如 `./youdaonote-export`），它会保留目录层级并下载大部分图片。

### 第 1 步：填写 Cookies

修复脚本需要重新抓取「新版 JSON 笔记」的原始数据，因此同样需要登录 Cookie。

1. 浏览器登录 https://note.youdao.com/web/
2. F12 → Application → Cookies → `https://note.youdao.com`
3. 复制下面三个的值，填入 `cookies.json`（可从 `cookies.json.example` 复制）：

```json
{
    "cookies": [
        ["YNOTE_CSTK", "替换为实际值", ".note.youdao.com", "/"],
        ["YNOTE_LOGIN", "替换为实际值", ".note.youdao.com", "/"],
        ["YNOTE_SESS", "替换为实际值", ".note.youdao.com", "/"]
    ]
}
```

> ⚠️ `cookies.json` 等于你的登录凭证，已在 `.gitignore` 中，**切勿提交或外传**。

### 第 2 步：修复表格 + 找回图片

```bash
# 1) 规范化所有 Markdown 表格（合并单元格补列、分隔行、统一 LF）
python fix_tables.py <导出目录> --apply

# 2) 重新抓取「新版 JSON 笔记」并用富文本转换器重转（含图片下载）
python reconvert.py <导出目录>            # 先试运行，只统计不写入
python reconvert.py <导出目录> --apply     # 确认无误后写入
```

例如：

```bash
python fix_tables.py ./youdaonote-export --apply
python reconvert.py  ./youdaonote-export --apply
```

> 注意执行顺序：**先 `fix_tables.py`，后 `reconvert.py`**。`reconvert.py` 的输出已是干净 GFM，不应再被 `fix_tables.py` 处理（否则会破坏单元格里的转义）。

### 第 3 步：导入思源笔记

1. 思源 → 右键某个笔记本 → **导入 → Markdown 文件** → 选择导出目录
2. 思源会按文件夹层级重建文档树，图片/附件作为资源导入

> 若之前导入过，建议先删掉旧的导入文档、**完全退出思源再重开**（清缓存重建索引），然后只导入一次，避免重复与冲突副本。

---

## 脚本说明

| 脚本 | 作用 |
|------|------|
| `ydapi.py` | 有道云笔记个人 API 精简客户端（Cookies 登录、列目录、下载笔记） |
| `ydjson2md.py` | 有道**新版 JSON 笔记** → Markdown 转换器：段落、有序/无序嵌套列表、图片、表格（数据表→GFM，布局表→单元格内 `<br>`+`<img>`）。也可单独转换一篇：`python ydjson2md.py <note_id> <输出.md>` |
| `fix_tables.py` | 把已导出 Markdown 里的表格规范化为标准 GFM：补齐合并单元格列数、统一 `---` 分隔行、CRLF→LF |
| `reconvert.py` | 编排器：遍历有道目录树，定位本地含表格的笔记，重新抓取 JSON 原文并用 `ydjson2md` 重转、下载缺失图片 |

---

## License

MIT
