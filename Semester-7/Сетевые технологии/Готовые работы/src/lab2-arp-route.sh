#!/bin/bash
# Run inside the prepared Debian lab VM.
set -x
ip netns exec lab16 arp -n
ip netns exec lab16 arp -s 192.0.2.254 02:00:00:00:16:fe
ip netns exec lab16 arp -n
ip netns exec lab16 route -n
ip netns exec lab16 arp -d 192.0.2.254
