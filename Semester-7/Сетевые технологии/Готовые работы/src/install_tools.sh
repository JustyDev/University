#!/bin/bash
# Только внутри отдельной Debian VM; запускать через sudo bash.
set -e
. /etc/os-release
[ "$ID" = debian ] || { echo 'Debian VM required'; exit 1; }
[ "$(id -u)" = 0 ] || { echo 'Use sudo bash inside the VM'; exit 1; }
[ "$(systemd-detect-virt)" != none ] || { echo 'Virtual machine required'; exit 1; }
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends xterm xvfb xauth imagemagick \
 wireshark tshark iputils-ping net-tools traceroute mtr-tiny finger \
 samba-common-bin man-db nano rename wget python3-scapy python3-crcmod \
 python3-bitstring fonts-dejavu-core iptables
