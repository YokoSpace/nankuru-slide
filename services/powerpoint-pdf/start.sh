#!/usr/bin/env bash
set -euo pipefail

if [[ "$#" != 0 && "$#" != 2 ]]; then
    echo "使い方: start.sh [Windows.iso officedeploymenttool.exe]" >&2
    exit 2
fi
if [[ "$#" == 2 ]]; then
    [[ -f "$1" && -f "$2" ]] || { echo "Windows ISOとOffice Deployment Toolを指定してください。" >&2; exit 1; }
    iso="$(realpath -- "$1")"
    odt="$(realpath -- "$2")"
fi

service_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$service_dir"
: "${NANKURU_WINDOWS_PASSWORD:?Windowsゲストのパスワードを環境変数に設定してください}"
NANKURU_UID="$(id -u)"
NANKURU_GID="$(id -g)"
export NANKURU_UID NANKURU_GID

umask 077
mkdir -p .runtime .runtime/jobs .runtime/windows
if [[ "$#" == 2 ]]; then
    stage() {
        local source="$1" destination="$2"
        # Dockur uses the ISO to identify the installed VM, so never replace it.
        if [[ -e "$destination" ]]; then
            cmp -s -- "$source" "$destination" || {
                echo "既存のセットアップ用ファイルと一致しません。 $destination" >&2
                return 1
            }
        else
            cp --reflink=auto -- "$source" "$destination.tmp"
            mv -- "$destination.tmp" "$destination"
        fi
    }
    stage "$iso" .runtime/windows.iso
    stage "$odt" .runtime/odt.exe
fi
[[ -s .runtime/windows.iso && -s .runtime/odt.exe ]] || { echo "Windows ISOとOffice Deployment Toolが必要です。" >&2; exit 1; }
# Stage trusted setup files on the OEM volume, never download scripts over HTTP.
mkdir -p .runtime/oem
cp oem/install.bat oem/bootstrap.ps1 windows/*.ps1 windows/powerpoint.xml .runtime/oem/
if [[ ! -s .runtime/oem/worker.token ]]; then
    od -An -N32 -tx1 /dev/urandom | tr -d ' \n' > .runtime/oem/worker.token
fi
rm -f .runtime/jobs/ready
docker compose up -d
