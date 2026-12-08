#!/bin/sh
# Run from a new dedicated directory on a Linux VPS with Docker Compose v2.
set -eu
umask 077
command -v docker >/dev/null
docker compose version >/dev/null
command -v curl >/dev/null
SC_SOURCE=${SC_SOURCE:-https://raw.githubusercontent.com/mfokusnik/sc/main}
mkdir -p deploy seed
# Do not overwrite local configuration or secrets on update.
if [ ! -f compose.vps.yaml ]; then curl -fsSL "$SC_SOURCE/compose.vps.yaml" -o compose.vps.yaml; fi
if [ ! -f deploy/Caddyfile ]; then curl -fsSL "$SC_SOURCE/deploy/Caddyfile" -o deploy/Caddyfile; fi
if [ ! -f .env ]; then
  password=$(od -An -N32 -tx1 /dev/urandom | tr -d ' \n')
  printf 'POSTGRES_PASSWORD=%s\nSC_IMAGE=%s\n' "$password" "${SC_IMAGE:-ghcr.io/mfokusnik/sc:latest}" > .env
fi
docker compose -f compose.vps.yaml pull
docker compose -f compose.vps.yaml up -d --wait
printf '\nSC запущен. С компьютера администратора откройте SSH-туннель:\n'
printf 'ssh -L 9232:127.0.0.1:9232 USER@VPS_IP\n'
printf 'Затем http://localhost:9232 → первичная настройка → Сайт сервисного центра → Сервер и домены.\n'
