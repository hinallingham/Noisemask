#!/usr/bin/env python3
"""MALTA2 生データからプレーンごとのノイズピクセル (ヒット数の多い順) ランキング top N を出す。

デコードは make_mask.py (= EventLoaderMALTA::decodeAndStore) と同じ。isDuplicate==1 は捨てる。
同じヒット数のピクセルは column, row の小さい順。

使い方:
    python3 find_noise.py <データディレクトリ> <run> [N]    # run_<run>_<plane>.root を全プレーン
    python3 find_noise.py <root_file> [N]                    # 1ファイルだけ
      N: 上位何個を出すか (デフォルト 10)
    出力: 画面 + (ディレクトリ指定時) <データディレクトリ>/../output/ に
        noise_top<N>_run<run>.txt : ランキング表
        mask_top<N>_run<run>.txt  : 上位 N 個を "MASK_PIXEL: column, row + 288" の形でプレーンごとにまとめたもの

列: 順位, column, row (corry 座標 = raw y - 288), raw y, ヒット数, そのプレーンの全ヒットに占める割合
(必要なパッケージは macro/requirements.txt。入れ方は macro/README.md)
"""
import glob
import os
import re
import sys

from make_mask import Y_OFFSET, count_pixels


def rank_lines(path, label, topn):
    """ランキング表の行と、MASK_PIXEL 形式の行 (row + 288) を返す。"""
    pix = count_pixels(path)
    hits = sum(n for *_, n in pix)
    head = f"# {label}  fired={len(pix)} hits={hits}  ({os.path.basename(path)})"
    lines, mask = [head], [head]
    if not pix:
        lines.append("  (ヒットなし)")
        return lines, mask
    lines.append(f"  {'rank':>4} {'col':>4} {'row':>4} {'raw_y':>5} {'hits':>8} {'share':>7}")
    for i, (x, y, n) in enumerate(pix[:topn], 1):
        row = y - Y_OFFSET
        lines.append(f"  {i:>4} {x:>4} {row:>4} {y:>5} {n:>8} {100 * n / hits:>6.2f}%")
        mask.append(f"MASK_PIXEL: {x}, {row + Y_OFFSET}")
    return lines, mask


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    target = sys.argv[1]

    if os.path.isfile(target):
        topn = int(sys.argv[2]) if len(sys.argv) > 2 else 10
        lines, mask = rank_lines(target, "FILE", topn)
        print("\n".join(lines + [""] + mask))
        return

    if len(sys.argv) < 3:
        sys.exit(__doc__)
    run = int(sys.argv[2])
    topn = int(sys.argv[3]) if len(sys.argv) > 3 else 10
    files = {}
    for f in glob.glob(os.path.join(target, "run_*_*.root")):
        m = re.match(r"run_(\d+)_(\d+)\.root$", os.path.basename(f))
        if m and int(m.group(1)) == run:
            files[int(m.group(2))] = f
    if not files:
        sys.exit(f"no run_*_*.root for run {run} in {target}")

    lines = [f"# find_noise.py {target} run={run} top{topn}  (row = corry y = raw y - {Y_OFFSET})"]
    mask = [f"# find_noise.py {target} run={run} top{topn}  MASK_PIXEL: column, row + {Y_OFFSET}",
            f"### RUN {run}"]
    for p in sorted(files):
        rl, ml = rank_lines(files[p], f"PLANE{p}", topn)
        lines += rl + [""]
        mask += ml + [""]
    print("\n".join(lines))
    print("\n".join(mask))
    outdir = os.path.join(os.path.dirname(os.path.abspath(target.rstrip("/"))), "output")
    os.makedirs(outdir, exist_ok=True)
    for name, body in [(f"noise_top{topn}_run{run}.txt", lines), (f"mask_top{topn}_run{run}.txt", mask)]:
        out = os.path.join(outdir, name)
        with open(out, "w") as fo:
            fo.write("\n".join(body) + "\n")
        print(f"-> {out}", file=sys.stderr)


if __name__ == "__main__":
    main()
