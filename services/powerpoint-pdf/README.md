# LinuxからPowerPointでPDFを作る

このディレクトリをLinuxサーバーにコピーして使えます。LinuxからPPTXを渡すと、専用Windows VMのPowerPointが `Microsoft Print to PDF` に印刷します。Linux側で用紙の余白を除き、元のPPTXの幅と高さでPDFを保存します。

## VMを用意する

1. x86-64 LinuxサーバーにDocker Compose v2と [uv](https://docs.astral.sh/uv/getting-started/installation/) を用意します。Dockerから `/dev/kvm` と `/dev/net/tun` が必要です。既定のVM構成は4 vCPU、8 GB RAM、64 GBの可変サイズディスクです。
2. Windows 11 Enterprise LTSC x64英語版のISOと、展開前のOffice Deployment Toolインストーラーを用意します。Windowsの利用条件は選んだメディアに従います。[Windows評価版](https://www.microsoft.com/en-us/evalcenter/download-windows-11-enterprise) · [Office Deployment Tool](https://www.microsoft.com/en-us/download/details.aspx?id=49117)
3. このディレクトリから次を実行します。専用のWindowsローカルアカウントに設定するパスワードを入力します。

```bash
read -rsp 'Windows guest password: ' NANKURU_WINDOWS_PASSWORD
echo
export NANKURU_WINDOWS_PASSWORD
./start.sh /path/to/windows.iso /path/to/officedeploymenttool.exe
```

初回はWindowsのインストールと自動ログオンに続き、Office Deployment ToolがPowerPointを導入します。セットアップは [Viewer Mode](https://learn.microsoft.com/ja-jp/microsoft-365-apps/licensing-activation/overview-viewer-mode) と既定プリンターを設定し、変換タスクをログオン時に起動します。Windows 11 24H2の旧ビルドでPDFプリンターを有効にできない場合は、Microsoft Update CatalogからKB5043080とKB5129195を取得して適用し、再起動します。初回はOffice CDNとMicrosoft Update Catalogへの接続が必要です。

変換タスクは専用ユーザーのOffice初回起動時のプライバシー設定を適用し、準備が整うと `.runtime/jobs/ready` が更新されます。状態は `docker compose logs windows bridge`、セットアップのログは `.runtime/jobs/setup.log` で確認できます。必要ならLinuxサーバーのループバックに公開されるポート8006からVM画面を確認できます。

再起動には引数なしの `./start.sh` を使います。Windowsディスクとインストーラーは `.runtime/` に残ります。VMの停止は `docker compose stop` で行います。

## 変換する

```bash
uv run --script convert.py /path/to/deck.pptx /path/to/deck.pdf
```

PPTXの印刷レイアウトは「フル ページ サイズのスライド」を使います。入力PPTXは変更せず、出力先に同名ファイルがあればエラーになります。変換はVMごとに1件ずつで、同じVM内で別のPowerPoint資料を開くと変換を中止します。印刷PDFの上限は256 MiB、印刷の制限時間は180秒です。Linux側が待つ時間は `--timeout` で変更できます。変換に使うフォントはWindowsゲストに用意してください。

## 検証する

次のコマンドは、Windowsへ実際に5種類のPPTXを渡し、スライド寸法、選択可能なテキスト、ページ端の図形を確認します。

```bash
uv run --script tests/smoke.py
```

VMイメージ、Officeのビルド、PyMuPDFのバージョンをスクリプトで指定しています。検証用Windows ISOのSHA-256は `67cec5865eaa037a72ddc633a717a10a2bed50778862267223ddb9c60ef5da68` です。環境を比較する場合は、ISO、Windows Updateの適用状況とフォントもそろえてください。
