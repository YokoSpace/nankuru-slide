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

## デスクトップから呼び出す

Python 3.10 以上で次のいずれかを明示的に実行します。成功時は出力パスを標準出力に書き、失敗時は標準エラーに理由を表示して終了します。別の変換エンジンへの自動切り替えは行いません。

```bash
# VM を動かしている Linux ホスト上で実行。Python 環境に PyMuPDF が必要
python3 client.py deck.pptx deck.pdf --backend windows

# Mac などから実行。接続先は SSH 設定のホスト名または user@host
NANKURU_WINDOWS_SSH_HOST=converter python3 client.py deck.pptx deck.pdf --backend windows-ssh
```

リポジトリのルートから、通常のCLIでも `render` と `check` にバックエンドを指定できます。

```bash
./nankuru render deck.pptx --out preview --backend windows
NANKURU_WINDOWS_SSH_HOST=converter ./nankuru check deck.pptx --backend windows-ssh
```

既定の `local` は PowerPoint for Mac または LibreOffice を使います。Windowsバックエンドはリポジトリに含まれる変換クライアントを使うため、Skill単体の配布には含まれません。

遠隔利用では、Linux 側で非対話 SSH の PATH に次の内容の実行ファイル `nankuru-powerpoint-pdf` を用意します。パスは配置先に合わせてください。Python 環境には convert.py と同じ PyMuPDF を用意します。

```sh
#!/bin/sh
exec /opt/nankuru/venv/bin/python /opt/nankuru/services/powerpoint-pdf/client.py --receive
```

SSH は登録済みのホスト鍵と非対話認証を使います。標準入力は PPTX、標準出力は PDF のバイト列専用です。ファイル名は送信しません。SSH 接続は10秒、転送を含む呼び出しは360秒で打ち切ります。SSH 切断後もホスト側の待機期限までは処理が続く場合があります。出力先にはハードリンクを作成できるファイルシステムが必要です。

## 運用と更新

- 非表示を含む全スライドを順番に印刷し、ページ数が一致したときだけ保存します。上限は500枚、各辺1～56インチ、入力と各PDFはそれぞれ256 MiBです。PPTXは2万項目、展開後合計1 GiB、`ppt/presentation.xml` と `ppt/presProps.xml` はそれぞれ4 MiBまでです。
- Viewer Mode では `PrintOptions.PrintHiddenSlides` への代入が `0x80048240` で失敗します。印刷設定が保存されている場合は、Windows の作業用コピーでのみ `prnPr` の `hiddenSlides` を有効にします。
- ワーカーの応答が30秒以上途絶えると変換を中止します。ホストは待機中のジョブを毎秒更新し、ワーカーは印刷中に約2秒ごとに確認します。ジョブの削除、15秒を超える更新停止、通信障害で印刷プロセスを止めます。PowerPoint の終了対象は記録した PID、開始時刻、セッションが一致したものに限ります。識別前の停止でプロセスが残った場合は専用 VM を確認してください。
- セットアップだけを昇格し、変換タスクは通常権限で実行します。ワーカーの障害ログはゲストの `%LOCALAPPDATA%\NankuruPowerPoint-worker.log` に追記し、1 MiB で前の1世代を残します。Office は初期導入後に自動更新されます。
- 初回起動時に信頼済みの OEM ファイルからスクリプトとワーカー用トークンをコピーし、コピー前後の SHA-256 を照合します。ジョブ用トークンは毎回発行します。内部 HTTP は暗号化されないため、専用 VM のネットワークから外部に公開しないでください。`.runtime/` は秘密情報を含みます。
- 旧ワーカーは新しいブリッジと互換性がありません。既存ゲストでは再起動だけで OEM の変更は反映されません。旧環境を保管し、別のディレクトリで新しい VM を初回セットアップしてから切り替えてください。

## 検証する

VM を使わないテストは `python3 -m unittest discover -s tests` で実行できます。PDF の検証には PyMuPDF が必要です。


次のコマンドは、Windowsへ実際に5種類のPPTXを渡し、スライド寸法、選択可能なテキスト、ページ端の図形、非表示スライドを印刷しない設定の資料でも全ページが出力されること、元のPPTXが変わらないことを確認します。

```bash
uv run --script tests/smoke.py
```

VMイメージ、Officeの初期ビルド、PyMuPDFのバージョンをスクリプトで指定しています。検証用Windows ISOのSHA-256は `67cec5865eaa037a72ddc633a717a10a2bed50778862267223ddb9c60ef5da68` です。環境を比較する場合は、ISO、Windows Updateの適用状況とフォントもそろえてください。
