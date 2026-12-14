# AVタイトル生成モデル（Gemma 4 E2B LoRA / GGUF）

[AV言語学](https://av-gengogaku.com/)の研究用モデルです。ジャンルと文字数帯を条件に、日本語のAV作品タイトル風の文字列を生成します。

## モデルと学習

- ベースモデルは Google の [Gemma 4 E2B IT](https://huggingface.co/google/gemma-4-E2B-it) です。
- FANZA/DMM API で収集した 2025 年の作品タイトル 33,994 件を基礎に、整形後の 31,741 件を学習、1,670 件を評価に使用しました。
- LoRA はランク 16、alpha 32、2 エポックで学習しました。LoRA をベースモデルにマージし、llama.cpp b13024 でテキスト推論用 GGUF Q4_K_M に量子化しました。
- 配布する GGUF はブラウザ版と同一です。結合後のファイル名は `gemma-4-e2b-titlegen-q4_k_m.gguf`、サイズは 3,426,657,824 バイトです。
- 結合後の SHA-256 は `0e76cd9e19410a4bbf6fb4d918f7c3b810a6883e6ec078c637e48fd1a35285a7` です。

## Windows x64 で使う

[Release v1.0.0](https://github.com/av-gengogaku/titlegen-model/releases/tag/v1.0.0) の [manifest.json](https://github.com/av-gengogaku/titlegen-model/releases/download/v1.0.0/manifest.json) にモデル2分割と同梱ランタイムそれぞれの URL、サイズ、SHA-256 が記載されています。ダウンロード、結合、展開には同じドライブに 8 GiB の空き容量を確保してください。

1. manifest の順番に各パートを取得し、サイズと SHA-256 を照合します。
2. part1、part2 の順にバイナリ連結し、結合後のサイズと SHA-256 を照合します。照合が済んだ後に分割ファイルを削除できます。
3. ランタイムの ZIP を検証して展開します。Windows x64 CPU 版の llama.cpp b13024 を同梱しています。
4. 展開したフォルダの PowerShell で次を実行します。終了する場合はサーバーを起動したコンソールで Ctrl+C を押します。

```powershell
.\llama-server.exe --model 'C:\path\to\gemma-4-e2b-titlegen-q4_k_m.gguf' --host 127.0.0.1 --port 8080 --n-gpu-layers 0 --ctx-size 256
```

`GET /health` が HTTP 200 を返すと推論可能です。`POST /completion` の `prompt` に `ジャンル: {genre} / 長さ: {band}\nタイトル:` を設定します。推奨値は `temperature=0.9`、`top_p=0.95`、`n_predict=120` です。

## 既知の出力上の制約

- 指定した文字数帯から外れたり、ハングルが混入したりする場合があります。
- 実在の出演者名が出力される場合や、実在の作品タイトルに一致・類似する場合があります。

## ライセンス

モデルは [Apache License 2.0](LICENSE-APACHE-2.0.txt)、llama.cpp は [MIT License](LICENSE-llama.cpp-MIT.txt) です。ランタイムに含まれる LLVM OpenMP のライセンスは [LICENSE-LLVM-OpenMP.txt](LICENSE-LLVM-OpenMP.txt) を参照してください。派生モデルへの変更内容と第三者の通知は [NOTICE](NOTICE) に記載しています。

本モデルは、AV言語学 研究ノート第14号『自然言語処理を活用した経営シミュレーションゲームの開発と、実プレイを通じた言語選択データの収集』の関連成果です。
