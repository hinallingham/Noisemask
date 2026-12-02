#!/usr/bin/env python3
"""ヒット数上位 N ピクセルだけを示す hitmap (全プレーン 1 枚)。

各プレーン: 薄いグレーで全ヒット分布 (背景, log), 上位 N を番号付き赤丸で重ね, 右に順位表。
上位 N がセンサー上で密集している場合 (例: run763 PLANE5 の右上端) はズーム inset を付ける。

使い方:
    python3 plot_top10_hitmap.py <データディレクトリ> <run> [N]
出力: <出力先>/<YYYY-MM-DD>_run<run>_top<N>_hitmap.{png,pdf,json}
    出力先 = 環境変数 MALTA2_PLOT_DIR があればそこ
           無ければ /home/hinata/output/plot/MALTA2/real_analyze/hitmap (/home/hinata/output がある機器)
           それも無ければ <データディレクトリ>/../output/plot
座標: column, row = corry 座標 (raw y - 288)
"""
import datetime
import glob
import json
import os
import re
import sys

from make_mask import Y_OFFSET, count_pixels  # numpy / uproot が無ければここで案内を出して終了

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    from matplotlib.colors import LogNorm
    from matplotlib.patches import Rectangle
except ImportError as e:
    sys.exit(f"{e}\n必要なパッケージがありません。macro/README.md の手順で入れてください:\n"
             f"  python3 -m pip install --user -r {os.path.join(os.path.dirname(os.path.abspath(__file__)), 'requirements.txt')}")

NCOL, NROW = 512, 224
# 出力先: 環境変数 MALTA2_PLOT_DIR があればそこ。無ければ hinata の機器の規約の場所、
# それも無い機器では <データディレクトリ>/../output/plot (main() で決める)
DEFAULT_OUTDIR = "/home/hinata/output/plot/MALTA2/real_analyze/hitmap"


def output_dir(datadir):
    if os.environ.get("MALTA2_PLOT_DIR"):
        return os.environ["MALTA2_PLOT_DIR"]
    if os.path.isdir(os.path.dirname(os.path.dirname(os.path.dirname(DEFAULT_OUTDIR)))):
        return DEFAULT_OUTDIR
    return os.path.join(os.path.dirname(os.path.abspath(datadir.rstrip("/"))), "output", "plot")


def draw_plane(ax_map, ax_tab, pix, plane, topn):
    H, F = sum(n for *_, n in pix), len(pix)
    img = np.zeros((NROW, NCOL))
    for x, y, n in pix:
        r = y - Y_OFFSET
        if 0 <= r < NROW and 0 <= x < NCOL:
            img[r, x] = n
    ax_map.set_facecolor("white")
    if H:
        ax_map.imshow(np.ma.masked_equal(img, 0), origin="lower", cmap="Greys",
                      norm=LogNorm(vmin=1, vmax=max(img.max(), 2)), alpha=0.55,
                      extent=(-0.5, NCOL - 0.5, -0.5, NROW - 0.5), aspect="auto",
                      interpolation="nearest")
    top = pix[:topn]
    xs = np.array([x for x, _, _ in top])
    rs = np.array([y - Y_OFFSET for _, y, _ in top])
    mean = H / F if F else 0

    def cluster(idx, dc, dr):
        """idx のピクセルを |dcol|<=dc, |drow|<=dr で union した塊のリスト"""
        lab = {i: i for i in idx}
        def root(i):
            while lab[i] != i:
                i = lab[i]
            return i
        for a in idx:
            for b in idx:
                if b < a and abs(xs[a] - xs[b]) <= dc and abs(rs[a] - rs[b]) <= dr:
                    lab[root(a)] = root(b)
        out = {}
        for i in idx:
            out.setdefault(root(i), []).append(i)
        return list(out.values())

    # 密集した塊 (隣接 3 px 以内で 4 個以上) は拡大 inset、残りは近いもの同士の番号をまとめて書く
    big = [g for g in cluster(list(range(len(top))), 3, 3) if len(g) >= 4]
    inbig = {i for g in big for i in g}
    groups = cluster([i for i in range(len(top)) if i not in inbig], 24, 18)

    ax_map.scatter(xs, rs, s=120, facecolor="none", edgecolor="red", linewidth=1.6, zorder=3)
    for g in groups:
        x, r = xs[g].mean(), rs[g].mean()
        # 端に近いと文字がはみ出すので内側へ
        dx = -14 if x > NCOL - 40 else 6
        dy = -12 if r > NROW - 20 else 5
        ax_map.annotate(",".join(str(i + 1) for i in sorted(g)), (x, r), xytext=(dx, dy),
                        textcoords="offset points", color="red", fontsize=9,
                        fontweight="bold", zorder=4, ha="left" if dx > 0 else "right")
    for g in big:
        gx, gr = xs[g], rs[g]
        x0, x1 = gx.min() - 2.5, min(gx.max() + 2.5, NCOL - 0.5)
        r0, r1 = gr.min() - 2.5, min(gr.max() + 2.5, NROW - 0.5)
        ax_map.add_patch(Rectangle((x0, r0), x1 - x0, r1 - r0, fill=False,
                                   edgecolor="tab:blue", linewidth=1.5, zorder=4))
        ax_map.annotate(f"{len(g)} pixels -> zoom", (x0, (r0 + r1) / 2), xytext=(-8, -18),
                        textcoords="offset points", ha="right", color="tab:blue", fontsize=8)
        left = (x0 + x1) / 2 > NCOL / 2
        low = (r0 + r1) / 2 > NROW / 2
        ins = ax_map.inset_axes([0.05 if left else 0.5, 0.08 if low else 0.38, 0.42, 0.55])
        ins.set_facecolor("white")
        # 各ピクセルを四角で塗り, 中に順位を書く
        cmap = plt.get_cmap("Reds")
        vmax = max(n for *_, n in top)
        for xx in range(int(np.ceil(x0)), int(x1) + 1):
            for rr in range(int(np.ceil(r0)), int(r1) + 1):
                if img[rr, xx] > 0:
                    ins.add_patch(Rectangle((xx - 0.5, rr - 0.5), 1, 1, facecolor="#dddddd",
                                            edgecolor="white", linewidth=0.5))
        for i in g:
            ins.add_patch(Rectangle((xs[i] - 0.5, rs[i] - 0.5), 1, 1,
                                    facecolor=cmap(0.35 + 0.6 * top[i][2] / vmax),
                                    edgecolor="red", linewidth=1.2))
            ins.text(xs[i], rs[i], str(i + 1), ha="center", va="center", fontsize=8,
                     fontweight="bold", color="white")
        ins.set_xlim(x0, x1)
        ins.set_ylim(r0, r1)
        ins.set_xticks(range(int(np.ceil(x0)), int(x1) + 1))
        ins.set_yticks(range(int(np.ceil(r0)), int(r1) + 1))
        ins.tick_params(labelsize=6, length=2, pad=1)
        ins.set_title("zoom (grey = other fired pixels)", fontsize=7, color="tab:blue", pad=2)
        for s in ins.spines.values():
            s.set_edgecolor("tab:blue")
            s.set_linewidth(1.5)

    ax_map.set_xlim(-0.5, NCOL - 0.5)
    ax_map.set_ylim(-0.5, NROW - 0.5)
    ax_map.set_xlabel("column")
    ax_map.set_ylabel("row (corry y)")
    ax_map.set_title(f"PLANE{plane}   hits={H:,}  fired={F:,}  mean={mean:.2f} hits/pixel",
                     fontsize=10, loc="left")

    # 順位表
    ax_tab.axis("off")
    if not top:
        ax_tab.text(0, 0.5, "(no hits)", fontsize=10)
        return
    ratio = [n / ((H - n) / (F - 1)) if F > 1 else 0 for *_, n in top]
    rows = [[str(i + 1), str(x), str(y - Y_OFFSET), f"{n:,}",
             f"{q:,.0f}" if q >= 10 else f"{q:.1f}"]
            for i, ((x, y, n), q) in enumerate(zip(top, ratio))]
    tab = ax_tab.table(cellText=rows, colLabels=["#", "col", "row", "hits", "ratio"],
                       colWidths=[0.11, 0.16, 0.16, 0.3, 0.27],
                       bbox=[0, 0, 1, 1], cellLoc="right", colLoc="right")
    tab.auto_set_font_size(False)
    tab.set_fontsize(8)
    for (r, c), cell in tab.get_celld().items():
        cell.set_linewidth(0.3)
        if r == 0:
            cell.set_text_props(fontweight="bold")
            cell.set_facecolor("#eeeeee")
        elif ratio[r - 1] > 10:
            cell.set_facecolor("#ffd6d6")


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    datadir, run = sys.argv[1], int(sys.argv[2])
    topn = int(sys.argv[3]) if len(sys.argv) > 3 else 10
    files = {}
    for f in glob.glob(os.path.join(datadir, "run_*_*.root")):
        m = re.match(r"run_(\d+)_(\d+)\.root$", os.path.basename(f))
        if m and int(m.group(1)) == run:
            files[int(m.group(2))] = f
    if not files:
        sys.exit(f"no files for run {run}")

    planes = sorted(files)
    fig = plt.figure(figsize=(16, 2.8 * ((len(planes) + 1) // 2) + 0.5))
    gs = fig.add_gridspec((len(planes) + 1) // 2, 4, width_ratios=[3.2, 1.6, 3.2, 1.6],
                          wspace=0.3, hspace=0.5, top=0.93)
    summary = {"run": run, "topn": topn, "source": os.path.abspath(datadir), "planes": {}}
    for k, p in enumerate(planes):
        pix = count_pixels(files[p])
        r, c = divmod(k, 2)
        draw_plane(fig.add_subplot(gs[r, 2 * c]), fig.add_subplot(gs[r, 2 * c + 1]), pix, p, topn)
        H, F = sum(n for *_, n in pix), len(pix)
        summary["planes"][str(p)] = {
            "hits": H, "fired": F, "mean": H / F if F else 0,
            "top": [{"col": x, "row": y - Y_OFFSET, "raw_y": y, "hits": n} for x, y, n in pix[:topn]]}
    fig.suptitle(f"MALTA2 run {run}: top {topn} pixels by hit count per plane"
                 f"   (red circle = top {topn}, grey = all hits [log], ratio = hits / mean of other fired pixels, pink = ratio > 10)",
                 fontsize=12, y=0.975)
    outdir = output_dir(datadir)
    os.makedirs(outdir, exist_ok=True)
    base = os.path.join(outdir,f"{datetime.date.today()}_run{run}_top{topn}_hitmap")
    fig.savefig(base + ".png", dpi=130, bbox_inches="tight")
    fig.savefig(base + ".pdf", bbox_inches="tight")
    with open(base + ".json", "w") as fo:
        json.dump(summary, fo, indent=1)
    print(base + ".png")


if __name__ == "__main__":
    main()
