#!/bin/bash
set -euo pipefail
dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec bash "$dir/skills/pstack-pptx/scripts/pptx_convert.sh" "$@"
