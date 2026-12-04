#!/bin/bash
set -e
. /etc/os-release
[ "$ID" = debian ] || { echo 'Run only inside the Debian lab VM'; exit 1; }
[ "$(systemd-detect-virt)" != none ] || { echo 'A virtual machine is required'; exit 1; }
command -v xterm >/dev/null
command -v iptables >/dev/null
export DEBIAN_FRONTEND=noninteractive
hostnamectl set-hostname lab-vm
mkdir -p /opt/netlab/evidence
chmod 777 /opt/netlab /opt/netlab/evidence
# Изолированный учебный сегмент с явно заданными адресами и MAC.
ip netns add lab16
ip link add lab-gw type veth peer name eth0 netns lab16
ip link set lab-gw address 02:00:00:00:16:01
ip addr add 192.0.2.1/24 dev lab-gw
ip link set lab-gw up
ip -n lab16 link set lo up
ip -n lab16 link set eth0 address 02:00:00:00:16:16
ip -n lab16 addr add 192.0.2.16/24 dev eth0
ip -n lab16 link set eth0 up
ip -n lab16 route add default via 192.0.2.1
mkdir -p /etc/netns/lab16
printf 'nameserver 1.1.1.1\n' > /etc/netns/lab16/resolv.conf
sysctl -qw net.ipv4.ip_forward=1
outdev=$(ip route show default | awk '{print $5;exit}')
iptables -t nat -A POSTROUTING -s 192.0.2.0/24 -o "$outdev" -j MASQUERADE
iptables -A FORWARD -i lab-gw -j ACCEPT
iptables -A FORWARD -o lab-gw -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
# Виртуальный X-сервер для настоящих скриншотов xterm и Wireshark.
nohup Xvfb :99 -screen 0 1280x900x24 >/opt/netlab/xvfb.log 2>&1 &
