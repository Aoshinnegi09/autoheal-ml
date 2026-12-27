#!/usr/bin/env bash
set +x
set -euo pipefail
cd "$(dirname "$0")"
case "${1:-}" in
  frontend) port=5173 ;;
  backend-copy|backend) port=8000 ;;
  *) echo "Use bash local-demo.sh frontend or bash local-demo.sh backend|backend-copy [A-M]"; exit 2 ;;
esac
if [[ -n "${2:-}" && ! "$2" =~ ^[A-M]$ ]]; then exit 2; fi
command -v ss >/dev/null || { echo "Need Linux ss for port checks."; exit 2; }
if [[ $1 == frontend ]]; then
  node="$PWD/frontend/.tools/node-v24.24.0-linux-x64/bin/node"
  if [[ ! -x $node ]]; then node=$(command -v node || true); fi
  if [[ -z $node || $("$node" -v) != v24.24.0 || ! -f frontend/node_modules/vite/bin/vite.js ]]; then
    echo 'Need Linux Node 24.24.0 and frontend dependencies. See docs/quick-start.md.'
    exit 2
  fi
elif [[ ! -x .venv/bin/python ]]; then
  echo 'Missing project .venv. See docs/quick-start.md.'
  exit 2
fi
listeners=$(ss -H -ltn "sport = :$port")
if [[ -n $listeners ]]; then
  echo "Port $port is occupied. Leave existing services alone and verify their identity."
  exit 1
fi
if [[ $1 == backend-copy ]]; then
  [[ -x /mnt/c/Windows/System32/clip.exe ]] || { echo "Use backend on native Linux."; exit 2; }
  echo 'This replaces the Windows clipboard without reading it. Disable clipboard history and sync first.'
  read -r -p 'Proceed with a new 30-minute demo token? [y/N] ' answer
  [[ $answer == y ]] || exit 1
fi
credential=(--copy-new-token)
if [[ $1 == backend ]]; then
  unset secret
  echo "Use a fresh random 43-character URL-safe demo secret generated in your password manager."
  read -rs -p "Temporary secret (hidden): " secret </dev/tty
  echo
  [[ $secret =~ ^[A-Za-z0-9_-]{43}$ ]] || { echo "Invalid format."; exit 2; }
  digest=$(printf '%s' "$secret" | sha256sum)
  unset secret
  credential=(--token-sha256 "${digest%% *}")
fi
ram=$(awk '/MemAvailable:/ {print int($2/1024)}' /proc/meminfo)
disk=$(df -Pm . | awk 'NR==2{print $4}')
if grep -qi microsoft /proc/sys/kernel/osrelease /proc/version || [[ -n ${WSL_INTEROP:-} ]]; then
  readarray -t host < <(powershell.exe -NoProfile -NonInteractive -Command '[math]::Floor((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1024); [math]::Floor((Get-PSDrive C).Free / 1MB)' | tr -d '\r')
else
  host=("$ram" "$disk")
fi
if [[ ! ${host[0]:-} =~ ^[0-9]+$ || ! ${host[1]:-} =~ ^[0-9]+$ ]] ||
   (( host[0]<1536 || host[1]<2048 || ram<1536 || disk<2048 )); then
  echo "Resource check failed. Need 1536 MiB RAM and 2048 MiB disk available on both systems."
  exit 1
fi
export RAYON_NUM_THREADS=1 GOMAXPROCS=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
if [[ $1 == frontend ]]; then
  cd frontend
  exec "$node" node_modules/vite/bin/vite.js
fi
args=()
if [[ -n ${2:-} ]]; then args=(--scenario "$2"); fi
exec .venv/bin/python -m autoheal.backend --demo --windows-ram-mib "${host[0]}" --windows-disk-mib "${host[1]}" "${credential[@]}" "${args[@]}"
