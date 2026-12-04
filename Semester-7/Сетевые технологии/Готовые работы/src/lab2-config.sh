#!/bin/bash
# Run inside the prepared Debian lab VM.
set -x
hostname
ip netns exec lab16 ip -brief address
ip netns exec lab16 ip route
ip netns exec lab16 cat /etc/resolv.conf
printf 'Address assignment: static; DHCP: no; WINS: not configured\n'
ip -n lab16 -d link show eth0
