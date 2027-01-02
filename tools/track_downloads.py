#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""下载量快照与趋势图（无第三方依赖）

每次运行从 GitHub Releases API 拉取每个 Release、每个安装包资产的 download_count：
  1) 写入 docs/downloads.json —— 每次运行记一条快照；同一天多次运行只保留当天最新一条
  2) 生成 docs/downloads.svg —— 累计下载趋势折线图 + 各 Release 下载量条形图
  3) 更新 README.md 中 <!-- DOWNLOADS:START --> 与 <!-- DOWNLOADS:END --> 之间的区块

用法：
  python tools/track_downloads.py                      # 抓取线上数据并更新
  python tools/track_downloads.py --fixture rel.json   # 用本地保存的 API 响应调试（不联网）
  GITHUB_TOKEN=ghp_xxx python tools/track_downloads.py # 可选：提高 API 配额（Actions 自带 token）

参数：
  --repo owner/name   仓库，默认 KiKiaaaaaa/33-desk-pet
  --date YYYY-MM-DD   覆盖快照日期（调试 / 补录用）
  --no-readme         只更新 json 与 svg，不动 README
"""
import argparse
import datetime
import html
import json
import math
import os
import sys
import urllib.request

REPO_DEFAULT = "KiKiaaaaaa/33-desk-pet"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
START = "<!-- DOWNLOADS:START -->"
END = "<!-- DOWNLOADS:END -->"

C_INK = "#2B2A3A"
C_SOFT = "#666378"
C_MUTE = "#9E9CB0"
C_PURPLE = "#8A6FE0"
C_PURPLE_L = "#9B7EDE"
C_PURPLE_2 = "#C4B2F0"
C_LINE = "#E7E3F2"
FONT = "'PingFang SC','Hiragino Sans GB','Microsoft YaHei',sans-serif"


# ---------------------------------------------------------------- 抓取
def fetch_releases(repo, api_root="https://api.github.com", token=None, fixture=None):
    """返回规范化后的 Release 列表（按发布时间升序，跳过 draft）。"""
    if fixture:
        with open(fixture, "r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        url = "%s/repos/%s/releases?per_page=100" % (api_root.rstrip("/"), repo)
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "ge-pet-downloads-tracker",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if token:
            headers["Authorization"] = "Bearer " + token
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.load(resp)
    if isinstance(data, dict) and data.get("message"):
        raise RuntimeError("GitHub API error: %s" % data.get("message"))
    out = []
    for rel in data or []:
        if rel.get("draft"):
            continue
        assets = []
        for a in rel.get("assets") or []:
            assets.append({
                "name": a.get("name", ""),
                "download_count": int(a.get("download_count") or 0),
                "size": int(a.get("size") or 0),
            })
        assets.sort(key=lambda a: a["name"])
        out.append({
            "tag": rel.get("tag_name") or "",
            "name": rel.get("name") or rel.get("tag_name") or "",
            "published_at": rel.get("published_at") or "",
            "prerelease": bool(rel.get("prerelease")),
            "assets": assets,
            "downloads": sum(a["download_count"] for a in assets),
        })
    out.sort(key=lambda r: (r["published_at"], r["tag"]))
    return out


# ---------------------------------------------------------------- 快照
def build_snapshot(releases, date_str, captured_at):
    """一次快照：每个 Release 及每个资产的下载量。"""
    rows = []
    for r in releases:
        rows.append({
            "tag": r["tag"],
            "downloads": r["downloads"],
            "assets": {a["name"]: a["download_count"] for a in r["assets"]},
        })
    return {
        "date": date_str,
        "captured_at": captured_at,
        "total": sum(r["downloads"] for r in rows),
        "releases": rows,
    }


def merge_doc(doc, repo, releases, snapshot):
    doc = dict(doc or {})
    doc["repo"] = repo
    doc["updated_at"] = snapshot["captured_at"]
    doc["releases"] = [{
        "tag": r["tag"], "name": r["name"], "published_at": r["published_at"],
        "prerelease": r["prerelease"],
        "assets": [a["name"] for a in r["assets"]],
    } for r in releases]
    snaps = list(doc.get("snapshots") or [])
    if snaps and snaps[-1].get("date") == snapshot["date"]:
        snaps[-1] = snapshot          # 同一天重复运行：覆盖当天快照
    else:
        snaps.append(snapshot)
    snaps.sort(key=lambda s: s.get("date", ""))
    doc["snapshots"] = snaps
    return doc


def _release_order(doc, snapshot):
    """按发布时间从新到旧排列 snapshot 里的 Release。"""
    meta = {r["tag"]: r for r in doc.get("releases") or []}
    rows = list(snapshot.get("releases") or [])

    def key(row):
        m = meta.get(row["tag"], {})
        return (m.get("published_at") or "", row["tag"])
    return sorted(rows, key=key, reverse=True)


# ---------------------------------------------------------------- SVG 趋势图
def _esc(s):
    return html.escape(str(s), quote=True)


def _nice_max(v):
    """Y 轴上限：取「好看」的整数，并保证能被 3 等分（图里 3 格网格线）。"""
    if v <= 4:
        return 6
    exp = 10 ** math.floor(math.log10(v))
    for m in (1, 1.25, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        if v <= m * exp:
            n = int(round(m * exp))
            return int(math.ceil(n / 3.0) * 3)
    return int(10 * exp)


def _fmt_int(v):
    return "{:,}".format(int(v))


def render_svg(doc):
    W, H = 880, 300
    snaps = list(doc.get("snapshots") or [])
    latest = snaps[-1] if snaps else {"date": "", "total": 0, "releases": []}
    total = int(latest.get("total") or 0)
    prev = snaps[-2] if len(snaps) >= 2 else None
    n_rel = len(latest.get("releases") or [])
    parts = []
    A = parts.append

    A('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" role="img" aria-label="下载量趋势">' % (W, H, W, H))
    A('<defs>')
    A('<linearGradient id="area" x1="0" y1="0" x2="0" y2="1">')
    A('<stop offset="0" stop-color="%s" stop-opacity="0.32"/>' % C_PURPLE_L)
    A('<stop offset="1" stop-color="%s" stop-opacity="0.02"/>' % C_PURPLE_L)
    A('</linearGradient>')
    A('<linearGradient id="bar" x1="0" y1="0" x2="1" y2="0">')
    A('<stop offset="0" stop-color="%s"/><stop offset="1" stop-color="%s"/>' % (C_PURPLE_L, C_PURPLE))
    A('</linearGradient>')
    A('</defs>')
    A('<rect x="0.5" y="0.5" width="%d" height="%d" rx="22" fill="#FFFFFF" stroke="%s"/>' % (W - 1, H - 1, C_LINE))
    A('<g font-family="%s">' % _esc(FONT.replace("'", "")))

    # 头部：累计下载 + 元信息
    A('<text x="28" y="32" font-size="13" fill="%s">累计下载（次）</text>' % C_MUTE)
    A('<text x="28" y="64" font-size="32" font-weight="800" fill="%s">%s<tspan font-size="15" font-weight="600" fill="%s"> 次</tspan></text>'
      % (C_PURPLE, _fmt_int(total), C_MUTE))
    meta_x = 852
    A('<text x="%d" y="34" font-size="13" text-anchor="end" fill="%s">更新于 %s</text>' % (meta_x, C_SOFT, _esc(latest.get("date") or "—")))
    sub = "共 %d 个 Release · 每日自动快照" % n_rel
    if prev is not None:
        delta = total - int(prev.get("total") or 0)
        sub = "较上次快照 %s%d · %s" % ("+" if delta >= 0 else "", delta, sub)
    A('<text x="%d" y="53" font-size="12" text-anchor="end" fill="%s">%s</text>' % (meta_x, C_MUTE, _esc(sub)))
    A('<line x1="28" y1="80" x2="852" y2="80" stroke="#EFEAF9" stroke-width="1.5"/>')

    # ---------------- 左：累计趋势折线
    x0, x1, y0, y1 = 70.0, 556.0, 104.0, 244.0
    ymax = _nice_max(max(total, 1))
    for i in range(4):
        val = ymax * i / 3.0
        y = y1 - (y1 - y0) * i / 3.0
        A('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1" %s/>'
          % (x0, y, x1, y, C_LINE, '' if i == 0 else 'stroke-dasharray="3 5"'))
        A('<text x="%.1f" y="%.1f" font-size="11" text-anchor="end" fill="%s">%s</text>'
          % (x0 - 10, y + 4, C_MUTE, _fmt_int(round(val))))
    A('<text x="28" y="98" font-size="0" fill="none">.</text>')

    if not snaps:
        A('<text x="%.1f" y="%.1f" font-size="14" text-anchor="middle" fill="%s">暂无快照</text>' % ((x0 + x1) / 2, (y0 + y1) / 2, C_MUTE))
    else:
        pts = []
        n = len(snaps)
        for i, s in enumerate(snaps):
            if n == 1:
                x = (x0 + x1) / 2.0
            else:
                x = x0 + (x1 - x0) * i / float(n - 1)
            v = int(s.get("total") or 0)
            y = y1 - (y1 - y0) * (v / float(ymax))
            pts.append((x, y, v, s.get("date") or ""))

        if n >= 2:
            # 面积 + 折线
            area = " ".join(["%.1f,%.1f" % (p[0], p[1]) for p in pts])
            A('<polygon points="%.1f,%.1f %s %.1f,%.1f" fill="url(#area)"/>' % (pts[0][0], y1, area, pts[-1][0], y1))
            A('<polyline points="%s" fill="none" stroke="%s" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>'
              % (" ".join(["%.1f,%.1f" % (p[0], p[1]) for p in pts]), C_PURPLE_L))

        # 数据点 + 数值标签（点多时只标首尾与最大）
        label_idx = set(range(n)) if n <= 8 else {0, n - 1, max(range(n), key=lambda i: pts[i][2])}
        for i, (x, y, v, d) in enumerate(pts):
            A('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="#FFFFFF" stroke="%s" stroke-width="3"/>' % (x, y, 5 if n > 1 else 7, C_PURPLE_L))
            if i in label_idx:
                anchor = "middle"
                if n > 1 and i == 0:
                    anchor = "start"
                elif n > 1 and i == n - 1:
                    anchor = "end"
                A('<text x="%.1f" y="%.1f" font-size="11" font-weight="700" text-anchor="%s" fill="%s">%s</text>'
                  % (x, max(92.0, y - 11), anchor, C_PURPLE, _fmt_int(v)))

        # 日期刻度
        if n == 1:
            picks = [0]
        elif n <= 6:
            picks = list(range(n))
        else:
            picks = sorted(set([0, n // 3, 2 * n // 3, n - 1]))
        for i in picks:
            x, _y, _v, d = pts[i]
            lbl = d[5:] if len(d) >= 10 else d
            anchor = "middle"
            if n > 1 and i == 0:
                anchor = "start"
            elif n > 1 and i == n - 1:
                anchor = "end"
            A('<text x="%.1f" y="266" font-size="11" text-anchor="%s" fill="%s">%s</text>' % (x, anchor, C_MUTE, _esc(lbl)))

    # ---------------- 右：各 Release 下载量
    A('<line x1="588" y1="98" x2="588" y2="266" stroke="#EFEAF9" stroke-width="1.5"/>')
    A('<text x="606" y="104" font-size="13" font-weight="700" fill="%s">各 Release 下载量</text>' % C_INK)
    rows = _release_order(doc, latest)
    if not rows:
        A('<text x="606" y="136" font-size="12" fill="%s">暂无 Release 数据</text>' % C_MUTE)
    else:
        mx = max([int(r.get("downloads") or 0) for r in rows] + [1])
        shown = rows[:4]
        for i, r in enumerate(shown):
            cy = 132 + i * 34
            A('<text x="606" y="%.1f" font-size="12" font-weight="700" fill="%s">%s</text>' % (cy + 4, C_INK, _esc(r["tag"])))
            bx0, bx1 = 670.0, 812.0
            bw = bx1 - bx0
            A('<rect x="%.1f" y="%.1f" width="%.1f" height="10" rx="5" fill="#F1EDFB"/>' % (bx0, cy - 4, bw))
            v = int(r.get("downloads") or 0)
            w = max(2.0, bw * v / float(mx)) if v > 0 else 0.0
            if w > 0:
                A('<rect x="%.1f" y="%.1f" width="%.1f" height="10" rx="5" fill="url(#bar)"/>' % (bx0, cy - 4, w))
            A('<text x="852" y="%.1f" font-size="12" font-weight="700" text-anchor="end" fill="%s">%s</text>' % (cy + 4, C_SOFT, _fmt_int(v)))
        if len(rows) > 4:
            rest = sum(int(r.get("downloads") or 0) for r in rows[4:])
            A('<text x="606" y="%.1f" font-size="11" fill="%s">其余 %d 个 Release 共 %s 次</text>' % (132 + 4 * 34 + 2, C_MUTE, len(rows) - 4, _fmt_int(rest)))

    A('</g></svg>')
    return "\n".join(parts) + "\n"


def write_svg(path, doc):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(render_svg(doc))


# ---------------------------------------------------------------- README 区块
def render_readme_block(doc):
    snaps = list(doc.get("snapshots") or [])
    latest = snaps[-1] if snaps else {"date": "—", "total": 0, "releases": []}
    prev = snaps[-2] if len(snaps) >= 2 else None
    total = int(latest.get("total") or 0)
    meta = {r["tag"]: r for r in doc.get("releases") or []}
    rows = _release_order(doc, latest)

    line = "**累计下载：%s 次** · 截至 %s" % (_fmt_int(total), latest.get("date") or "—")
    if prev is not None:
        delta = total - int(prev.get("total") or 0)
        line += " · 较上次快照 %s%s" % ("+" if delta >= 0 else "", _fmt_int(delta) if abs(delta) < 10000 else delta)
    line += " · 共 %d 个 Release · 每日自动快照" % len(rows)

    out = [line, "", "![下载量趋势](docs/downloads.svg)", ""]
    out.append("| Release | 发布时间 | 下载量 | 各安装包下载 |")
    out.append("| --- | --- | ---: | --- |")
    if not rows:
        out.append("| — | — | 0 | 暂无 Release |")
    for r in rows:
        m = meta.get(r["tag"], {})
        pub = (m.get("published_at") or "")[:10] or "—"
        assets = r.get("assets") or {}
        if assets:
            files = " · ".join("`%s` %s" % (k, _fmt_int(v)) for k, v in assets.items())
        else:
            files = "—"
        out.append("| **%s** | %s | **%s** | %s |" % (r["tag"], pub, _fmt_int(r.get("downloads") or 0), files))
    out.append("")
    out.append("> 数据来自 GitHub Releases API：`docs/downloads.json` 每天存一条快照（每个 Release / 每个安装包的下载量），"
               "`docs/downloads.svg` 与上表由 `tools/track_downloads.py` 生成，GitHub Actions 每天自动更新。")
    return "\n".join(out)


def update_readme(path, block):
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    i = text.find(START)
    j = text.find(END)
    if i < 0 or j < 0 or j < i:
        raise RuntimeError("README 中缺少 %s / %s 标记" % (START, END))
    new = text[:i + len(START)] + "\n\n" + block + "\n\n" + text[j:]
    if new != text:
        with open(path, "w", encoding="utf-8") as f:
            f.write(new)
        return True
    return False


# ---------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser(description="鸽的桌宠 · 下载量快照与趋势图")
    ap.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY") or REPO_DEFAULT)
    ap.add_argument("--api-root", default=os.environ.get("GITHUB_API_URL") or "https://api.github.com")
    ap.add_argument("--fixture", help="本地 Release API JSON（调试用，不联网）")
    ap.add_argument("--data", default=os.path.join(ROOT, "docs", "downloads.json"))
    ap.add_argument("--svg", default=os.path.join(ROOT, "docs", "downloads.svg"))
    ap.add_argument("--readme", default=os.path.join(ROOT, "README.md"))
    ap.add_argument("--date", help="覆盖快照日期 YYYY-MM-DD")
    ap.add_argument("--no-readme", action="store_true")
    args = ap.parse_args(argv)

    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    releases = fetch_releases(args.repo, args.api_root, token, args.fixture)

    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    date_str = args.date or now.strftime("%Y-%m-%d")
    captured_at = now.strftime("%Y-%m-%dT%H:%M:%SZ")

    doc = {"repo": args.repo, "updated_at": "", "releases": [], "snapshots": []}
    if os.path.exists(args.data):
        try:
            with open(args.data, "r", encoding="utf-8") as f:
                doc = json.load(f)
        except Exception as e:
            print("warning: %s 读取失败（将重建）: %s" % (args.data, e), file=sys.stderr)

    snap = build_snapshot(releases, date_str, captured_at)
    doc = merge_doc(doc, args.repo, releases, snap)

    os.makedirs(os.path.dirname(os.path.abspath(args.data)), exist_ok=True)
    with open(args.data, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
        f.write("\n")

    write_svg(args.svg, doc)

    readme_changed = False
    if not args.no_readme and os.path.exists(args.readme):
        readme_changed = update_readme(args.readme, render_readme_block(doc))

    print("snapshot %s | total=%d | releases=%d | snapshots=%d" % (date_str, snap["total"], len(releases), len(doc["snapshots"])))
    for r in snap["releases"]:
        print("  %-10s %6d  %s" % (r["tag"], r["downloads"], ", ".join("%s=%d" % (k, v) for k, v in r["assets"].items())))
    print("updated: %s%s%s%s" % (args.data, " + " + args.svg, " + README" if readme_changed else (" (README 无变化)" if not args.no_readme else ""), ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
