#!/bin/sh
# Run from a new dedicated directory on a Linux VPS with Docker Compose v2.
set -eu
umask 077
command -v docker >/dev/null && docker compose version >/dev/null || { echo 'Требуется Docker с плагином Compose v2.' >&2; exit 1; }
command -v curl >/dev/null || { echo 'Для загрузки файлов требуется curl.' >&2; exit 1; }
SC_SOURCE=${SC_SOURCE:-https://raw.githubusercontent.com/mfokusnik/sc/main}
mkdir -p deploy seed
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
printf '\nSC запущен. С компьютера администратора откройте SSH-туннель:\n'
printf 'ssh -L 9232:127.0.0.1:9232 USER@VPS_IP\n'
printf 'Затем http://localhost:9232 → первичная настройка → Сайт сервисного центра → Сервер и домены.\n'
