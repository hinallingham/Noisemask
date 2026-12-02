#!/usr/bin/env python3
"""MALTA2 生データ (run_XXXXXX_<plane>.root, TTree "MALTA") からマスクすべきピクセルをプレーンごとに出す。

デコードは EventLoaderMALTA::decodeAndStore と同じ (isDuplicate==1 は捨てる):
    x = dcolumn*2 + (pix > 7)
    y = group*16 + 8*parity + pix%8          <- y-288 はしない (= corry 座標の +288)

判定 (mode):
    10 (デフォルト) : n > 10 * mean_others   mean_others = (全ヒット - n) / (反応ピクセル数 - 1)
    top10           : ヒット数上位 10 個 (同数は column, row の小さい順)

使い方:
    python3 make_mask.py <データディレクトリ> [run] [mode]
      run を省略するとディレクトリ内の全 run を処理
    出力: 画面 + <データディレクトリ>/../output/TBL_2026Dec.txt
"""
import glob
import os
import re
import sys

try:
    import numpy as np
    import uproot
except ImportError as e:
    sys.exit(f"{e}\n必要なパッケージがありません。macro/README.md の手順で入れてください:\n"
             f"  python3 -m pip install --user -r {os.path.join(os.path.dirname(os.path.abspath(__file__)), 'requirements.txt')}")

Y_OFFSET = 288
OUTNAME = "TBL_2026Dec.txt"


def count_pixels(path):
    t = uproot.open(path)["MALTA"]
    a = t.arrays(["pixel", "group", "parity", "dcolumn", "isDuplicate"], library="np")
    keep = a["isDuplicate"] != 1
    pixel = a["pixel"][keep].astype(np.int64)
    group = a["group"][keep].astype(np.int64)
    parity = a["parity"][keep].astype(np.int64)
    dcol = a["dcolumn"][keep].astype(np.int64)
    xs, ys = [], []
    for pix in range(16):
        hit = ((pixel >> pix) & 1) == 1
        xs.append(dcol[hit] * 2 + (1 if pix > 7 else 0))
        ys.append(group[hit] * 16 + np.where(parity[hit] == 1, 8, 0) + pix % 8)
    x, y = np.concatenate(xs), np.concatenate(ys)
    if x.size == 0:
        return []
    xy, n = np.unique(np.stack([x, y], axis=1), axis=0, return_counts=True)  # (x, y) 昇順
    order = np.argsort(-n, kind="stable")
    return [(int(xy[i, 0]), int(xy[i, 1]), int(n[i])) for i in order]


def select(pix, mode):
    if mode.startswith("top"):
        return pix[: int(mode[3:])]
    factor = float(mode)
    H, F = sum(n for *_, n in pix), len(pix)
    if F < 2:
        return []
    return [(x, y, n) for x, y, n in pix if n > factor * (H - n) / (F - 1)]


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    datadir = sys.argv[1]
    run = int(sys.argv[2]) if len(sys.argv) > 2 else None
    mode = sys.argv[3] if len(sys.argv) > 3 else "10"

    files = {}
    for f in glob.glob(os.path.join(datadir, "run_*_*.root")):
        m = re.match(r"run_(\d+)_(\d+)\.root$", os.path.basename(f))
        if m and (run is None or int(m.group(1)) == run):
            files.setdefault(int(m.group(1)), {})[int(m.group(2))] = f
    if not files:
        sys.exit(f"no run_*_*.root in {datadir}" + (f" for run {run}" if run is not None else ""))

    lines = [f"# make_mask.py {datadir} mode={mode}  (y = raw, corry y + {Y_OFFSET})"]
    for r in sorted(files):
        lines.append(f"### RUN {r}")
        for p in sorted(files[r]):
            pix = count_pixels(files[r][p])
            masked = select(pix, mode)
            lines.append(f"# PLANE{p}  fired={len(pix)} hits={sum(n for *_, n in pix)} masked={len(masked)}")
            lines += [f"MASK_PIXEL: {x}, {y}" for x, y, _ in masked]
            lines.append("")

    text = "\n".join(lines)
    print(text)
    outdir = os.path.join(os.path.dirname(os.path.abspath(datadir.rstrip("/"))), "output")
    os.makedirs(outdir, exist_ok=True)
    out = os.path.join(outdir, OUTNAME)
    with open(out, "w") as fo:
        fo.write(text + "\n")
    print(f"-> {out}", file=sys.stderr)


if __name__ == "__main__":
    main()
