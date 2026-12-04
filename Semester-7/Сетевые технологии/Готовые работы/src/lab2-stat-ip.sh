#!/bin/bash
# Run inside the prepared Debian lab VM.
set -x
ip netns exec lab16 netstat -s | sed -n '/^Ip:/,/^Icmp:/p'
ip netns exec lab16 netstat -antu
