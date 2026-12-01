"""探索深度报表：回答「访客到底走了多深、是被谁带进去的」。

为什么需要（2026-12-01）：
    之前只知道「哪个 IP 看了哪个路径」，不知道它是从哪一步走到那一步的。
    于是「优化后有没有更深」根本没法判断——改完还是靠感觉。

    `nav_edges` 表记录 (from_path -> to_path, 来源归类)：只存路径与归类，
    不存 IP、不存完整 URL，聚合后看不出个体。

用法：
    python tools/depth_report.py
    python tools/depth_report.py --days 7
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import app.config as cfg  # noqa: E402

OPERATOR = "101.71.52.%"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=0, help="只看最近 N 天（默认全量）")
    args = ap.parse_args()

    conn = sqlite3.connect(cfg.SQLITE_PATH, timeout=10)
    conn.row_factory = sqlite3.Row

    cutoff = ""
    params: tuple = ()
    if args.days > 0:
        cutoff = (datetime.now(timezone.utc).date() - timedelta(days=args.days)).isoformat()
        params = (cutoff,)

    # 1) 深度分布（每个 IP 命中多少个不同路径）
    where = "WHERE ip NOT LIKE ?" + (" AND day >= ?" if cutoff else "")
    p = (OPERATOR, *params)
    depth = defaultdict(set)
    for r in conn.execute(
        f"SELECT ip, path FROM reads {where} GROUP BY ip, path", p
    ):
        depth[r["ip"]].add(r["path"])
    buckets = Counter(min(len(v), 10) for v in depth.values())
    total_ips = sum(buckets.values())

    print(f"  访客深度（{total_ips} 个独立 IP）")
    print(f"  {'不同路径数':<10}{'IP 数':>6}{'占比':>8}")
    for k in sorted(buckets):
        label = "10+" if k >= 10 else str(k)
        print(f"  {label:<12}{buckets[k]:>6}{100.0 * buckets[k] / max(1, total_ips):>7.0f}%")
    deep = sum(v for k, v in buckets.items() if k >= 3)
    print(f"  → 走了 3 步以上的：{deep} 个（{100.0 * deep / max(1, total_ips):.0f}%）\n")

    # 2) 来源归类
    nw = "WHERE 1=1" + (" AND day >= ?" if cutoff else "")
    np_ = params
    print("  进入来源（nav_edges）")
    rows = list(
        conn.execute(
            f"SELECT ref_class, SUM(count) n FROM nav_edges {nw} GROUP BY ref_class ORDER BY n DESC", np_
        )
    )
    if not rows:
        print("    （还没有记录——新表从 2026-12-01 起才有数据）")
    for r in rows:
        print(f"    {r['ref_class']:<14}{r['n']:>6} 次")

    # 3) 站内跳转 Top
    print("\n  站内跳转 Top 10（from -> to）")
    rows = list(
        conn.execute(
            f"SELECT from_path, to_path, ref_class, SUM(count) n FROM nav_edges {nw} "
            f"GROUP BY from_path, to_path, ref_class ORDER BY n DESC LIMIT 10",
            np_,
        )
    )
    if not rows:
        print("    （还没有站内跳转记录）")
    for r in rows:
        src = r["from_path"] or "(直接进入)"
        print(f"    {src:<20} -> {r['to_path']:<18} {r['ref_class']:<12} x{r['n']}")

    # 4) 外部来源域名
    print("\n  外部来源（referer 域名）Top 8")
    rows = list(
        conn.execute(
            f"SELECT from_path, SUM(count) n FROM nav_edges {nw} AND ref_class='external'"
            f" GROUP BY from_path ORDER BY n DESC LIMIT 8",
            np_,
        )
    )
    if not rows:
        print("    （暂无）")
    for r in rows:
        print(f"    {(r['from_path'] or '-'):<32}{r['n']:>5} 次")

    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
