#!/usr/bin/env bash
set -euo pipefail

if [[ ${EUID} -ne 0 ]]; then
  echo "Run with sudo: sudo ./install.sh" >&2
  exit 1
fi

SOURCE_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
INSTALL_ROOT=/opt/smart-grid

apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y docker.io tcpdump curl jq

install -d -o ot -g ot "${INSTALL_ROOT}/generator" "${INSTALL_ROOT}/fuxa"
install -m 0755 -o ot -g ot "${SOURCE_DIR}/process_simulator.py" \
  "${INSTALL_ROOT}/generator/process_simulator.py"
install -m 0755 -o ot -g ot "${SOURCE_DIR}/configure_fuxa.py" \
  "${INSTALL_ROOT}/fuxa/configure_fuxa.py"

install -m 0644 "${SOURCE_DIR}/smart-grid-process.service" \
  /etc/systemd/system/smart-grid-process.service
systemctl daemon-reload
systemctl enable --now smart-grid-process.service

systemctl enable --now docker
for directory in appdata db logs images; do
  install -d "${INSTALL_ROOT}/fuxa/${directory}"
done

docker pull frangoteam/fuxa:latest
docker rm -f fuxa >/dev/null 2>&1 || true
docker run -d \
  --name fuxa \
  --restart unless-stopped \
  --network host \
  -v "${INSTALL_ROOT}/fuxa/appdata:/usr/src/app/FUXA/server/_appdata" \
  -v "${INSTALL_ROOT}/fuxa/db:/usr/src/app/FUXA/server/_db" \
  -v "${INSTALL_ROOT}/fuxa/logs:/usr/src/app/FUXA/server/_logs" \
  -v "${INSTALL_ROOT}/fuxa/images:/usr/src/app/FUXA/server/_images" \
  frangoteam/fuxa:latest

for _ in $(seq 1 45); do
  if curl -fsS http://127.0.0.1:1881/api/version >/dev/null; then
    break
  fi
  sleep 1
done
docker exec fuxa sh -lc \
  'cd /usr/src/app/FUXA/server && npm install modbus-serial@8.0.19 --no-audit --no-fund'
docker restart fuxa >/dev/null
python3 "${INSTALL_ROOT}/fuxa/configure_fuxa.py" \
  --backup "${INSTALL_ROOT}/fuxa/project-before-smart-grid.json"

echo "Smart-grid process: Modbus TCP port 5020, unit IDs 1 and 2"
echo "FUXA: http://SERVER_IP:1881"
