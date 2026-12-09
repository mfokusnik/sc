#!/bin/sh
# Run from a new dedicated directory on a Linux VPS with Docker Compose v2.
set -eu
umask 077
command -v docker >/dev/null && docker compose version >/dev/null || { echo 'Требуется Docker с плагином Compose v2.' >&2; exit 1; }
command -v curl >/dev/null || { echo 'Для загрузки файлов требуется curl.' >&2; exit 1; }
SC_SOURCE=${SC_SOURCE:-https://raw.githubusercontent.com/mfokusnik/sc/main}
mkdir -p deploy
# The web container runs as a non-root user and probes two fixed seed filenames.
if [ ! -d seed ]; then mkdir -m 711 seed; fi
# Do not overwrite local configuration or secrets on update.
stage=$(mktemp -d ./.sc-install.XXXXXX)
trap 'rm -rf "$stage"' EXIT
trap 'exit 1' HUP INT TERM
for file in compose.vps.yaml deploy/Caddyfile; do
  if [ ! -f "$file" ]; then
    curl -fsSL "$SC_SOURCE/$file" -o "$stage/download"
    test -s "$stage/download"
    mv "$stage/download" "$file"
  fi
done
if [ ! -f .env ]; then
  password=$(od -An -N32 -tx1 /dev/urandom | tr -d ' \n')
  printf 'POSTGRES_PASSWORD=%s\nSC_IMAGE=%s\n' "$password" "${SC_IMAGE:-ghcr.io/mfokusnik/sc:latest}" > "$stage/env"
  mv "$stage/env" .env
fi
docker compose -f compose.vps.yaml pull
docker compose -f compose.vps.yaml up -d --wait
docker compose -f compose.vps.yaml exec -T \
  -e "SC_PUBLIC_IP=${SC_PUBLIC_IP:-}" -e "SSH_CONNECTION=${SSH_CONNECTION:-}" \
  -e "SC_FIRST_ACCESS=${SC_FIRST_ACCESS:-}" web python -m app.vps_first_access
