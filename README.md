# MALTA2 study/macro — 生データのノイズピクセル解析

MALTA2 の生データ `run_<run>_<plane>.root`（TTree `MALTA`）から、ノイズピクセルのランキング・マスク用リスト・ヒットマップを作るスクリプト。
ROOT は不要（uproot で読む）。

| スクリプト | 内容 |
|---|---|
| `find_noise.py` | プレーンごとにヒット数の多い順に上位 N ピクセルを出す。同時に `MASK_PIXEL: column, row + 288` の形のリストも作る |
| `plot_top10_hitmap.py` | 上位 N ピクセルを番号付きでヒットマップに重ねた図（png/pdf/json） |
| `make_mask.py` | マスクするピクセルを `MASK_PIXEL: x, y` 形式で出す（上位 N 個、または平均の N 倍より多いもの） |

3 つとも同じディレクトリに置くこと（`find_noise.py` と `plot_top10_hitmap.py` は `make_mask.py` を import する）。

## セットアップ（新しい機器で 1 回だけ）

Python 3.8 以上が必要。その機器の Python に、自分のユーザーだけでパッケージを入れる（root 権限は不要）。

```bash
cd <このディレクトリ>
python3 -m pip install --user -r requirements.txt
```

その後は `python3 find_noise.py ...` のようにそのまま使える。

- 入ったか確認: `python3 -c "import numpy, uproot, matplotlib"` で何も出なければ OK。
- `python3` が複数ある機器では、pip を実行した `python3` と同じものでスクリプトを実行すること（`which python3` で確認）。
- `error: externally-managed-environment` と出て入れられない場合（新しい Ubuntu / Debian など）は、
  `python3 -m pip install --user --break-system-packages -r requirements.txt` とする。`--user` なのでシステムの Python のファイルは変更されない。

パッケージが足りないとき、スクリプトは「必要なパッケージがありません」と表示して、入れるコマンドを教えてくれる。

## ディレクトリ構成

```
study/
├── data/      run_000763_0.root ... run_000763_6.root   (生データ)
├── macro/     このディレクトリ
└── output/    テキストの出力（自動で作られる）
```

出力は `<データディレクトリ>/../output/` に書かれる。

## 使い方

```bash
cd macro
python3 find_noise.py ../data 763              # run 763 の全プレーン、上位 10 個
python3 find_noise.py ../data 763 20           # 上位 20 個
python3 find_noise.py ../data/run_000763_5.root  # 1 ファイルだけ（画面に出すだけ）
#  -> ../output/noise_top<N>_run<run>.txt  (ランキング表)
#     ../output/mask_top<N>_run<run>.txt   (MASK_PIXEL: column, row + 288)

python3 plot_top10_hitmap.py ../data 763       # 上位 10 個のヒットマップ
#  -> <出力先>/<日付>_run763_top10_hitmap.{png,pdf,json}

python3 make_mask.py ../data 763 top10         # 上位 10 個を MASK_PIXEL 形式で
python3 make_mask.py ../data 763               # 他のピクセルの平均の 10 倍より多いもの
python3 make_mask.py ../data                   # データディレクトリの全 run
#  -> ../output/TBL_2026Dec.txt
```

### 図の出力先（plot_top10_hitmap.py）

1. 環境変数 `MALTA2_PLOT_DIR` があれば、そこに出す: `MALTA2_PLOT_DIR=~/plots python3 plot_top10_hitmap.py ../data 763`
2. 無ければ `/home/hinata/output/plot/MALTA2/real_analyze/hitmap`（`/home/hinata/output` がある機器のみ）
3. それも無ければ `<データディレクトリ>/../output/plot`

## 注意

- `make_mask.py` は毎回 `../output/TBL_2026Dec.txt` を**上書き**する。前の内容を残したいときは、先にコピーしておく。
- 座標: ランキング表と図の row は corry と同じ座標（raw y − 288）。`MASK_PIXEL` の y は row + 288（= raw y）。
- ノイズが無いプレーンでも上位 N 個は必ず出る。ノイズかどうかは hits と share（全ヒットに占める割合）で判断する。
- デコードは corry の `EventLoaderMALTA::decodeAndStore` と同じ。`isDuplicate == 1` のヒットは捨てる。
