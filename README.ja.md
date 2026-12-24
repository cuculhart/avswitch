# cuculhart AV Output Switcher for X11 「SHIRUBAL」

[English README](README.md)

Linux Mint 系デスクトップ（**Cinnamon / MATE / XFCE**、X11）向けの
常駐型トレイユーティリティ。コマンドを叩かずに
**映像出力先と音声出力先**を GUI から切り替えられます。

## 機能

### 映像出力

- モニターカード形式の一覧（接続状態・ON/OFF・プロパティ）
- モニターごとの有効/無効（`xrandr --output ... --off`）
- 解像度・リフレッシュレート・向き・並び順・プライマリ指定
- 表示モード: **拡張 / ミラー / シングル**
  - モニター数による自動モード選択（1台→シングル）
  - プライマリチェックの排他制御
  - ミラー時は全モニター共通の解像度を自動選択
- 検証: シングルは1台以上、拡張/ミラーは2台以上のONが必要

### 音声出力

- デフォルト出力先の選択（内蔵スピーカー / HDMI / USB / Bluetooth）
- 未アクティブなプロファイル（例: HDMI）も選択肢として表示
- 音量スライダー + ミュートトグル
- テスト再生（Aコードの p-i-m-i-a-i-m-i アルペジオ、合成音）

### 共通

- プロファイル: 映像構成 + 音声デバイスをまとめて保存・適用
- ログイン時自動起動（トレイメニュー）
- 単一インスタンス（二重起動で既存ウィンドウを前面表示）
- About ダイアログ（バージョン、https://cuculhart.com）
- 「システム構成を再取得」ボタン
- 日本語 / English 切替（トレイメニュー、次回起動時に適用）

## 動作要件

- Linux Mint（Cinnamon / MATE）または Mint XFCE / Xubuntu — **X11 セッション**
- Python 3.10+, PySide6
- `xrandr`（x11-xserver-utils パッケージ）
- `pactl`（PulseAudio または PipeWire + pipewire-pulse）
- `libxcb-cursor0`（Qt xcb プラグインに必要）
- `paplay`（テスト再生用、任意）

## インストール・起動

### ソースから

```bash
python3 -m pip install --user PySide6
python3 -m pip install --user -e .
avswitch
```

### .deb パッケージ

[Releases](https://github.com/cuculhart/avswitch/releases) ページから
`avswitch-0.3.0-amd64.deb` をダウンロードして:

```bash
sudo dpkg -i avswitch-0.3.0-amd64.deb
```

## ライセンス

MIT — [LICENSE.txt](LICENSE.txt) を参照
