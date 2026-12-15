#!/usr/bin/env bash
# Write only a verified private bin directory to stdout. The calling step
# keeps system Python and disables evidence on any bootstrap failure.
set -euo pipefail
umask 077
[[ ${RUNNER_OS:-} == Linux && ${RUNNER_ARCH:-} == X64 ]]
digest=aaa35bdf0d0e1319bebdeb87b480c990ad47aecf3d76ac20bcfcb4f482907aaa
url=https://github.com/astral-sh/python-build-standalone/releases/download/20261211/cpython-3.14.11%2B20261211-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz
work=$(mktemp -d "${RUNNER_TEMP:?}/audit-python.XXXXXXXX")
cd "$work"
archive="p90-$digest.tar.gz"
cache=${XDG_CACHE_HOME:-}
verify() {
  printf '%s  %s\n' "$digest" "$archive" | sha256sum --check --status
}
# Verify a private copy, never execute or extract from the writable cache.
if [[ -n $cache && -f $cache/$archive && ! -L $cache/$archive ]] &&
   head -c 32761524 "$cache/$archive" > "$archive" && verify; then
  echo "Using verified audit Python archive" >&2
else
  download() {
    curl --proto '=https' --proto-redir '=https' -fsSL --connect-timeout 5 --max-time 30 \
      --max-filesize 32761523 -o "$archive" "$url"
  }
  # One early DNS or connection timeout can recover within the 45s setup limit.
  download || {
    rc=$?
    (( (rc == 6 || rc == 28) && SECONDS < 10 )) || exit "$rc"
    download
  }
  verify
  if [[ ${GITHUB_EVENT_NAME:-} == push && ${GITHUB_REF:-} == refs/heads/main &&
        -n $cache && -d $cache && ! -L $cache ]]; then
    # Publish once. Concurrent writers can lose the race without replacing a file.
    if tmp=$(mktemp "$cache/.p90.XXXXXXXX") && cp "$archive" "$tmp" && ln -T "$tmp" "$cache/$archive"; then
      echo "Cached audit Python archive" >&2
    else
      echo "Audit Python cache already populated or unavailable" >&2
    fi
    if [[ -n ${tmp:-} ]]; then rm -f -- "$tmp"; fi
  fi
fi
tar -xzf "$archive"
python/bin/python3 -I -c 'import sys; sys.exit(sys.version_info[:3] != (3, 14, 11))'
printf '%s/python/bin\n' "$work"
