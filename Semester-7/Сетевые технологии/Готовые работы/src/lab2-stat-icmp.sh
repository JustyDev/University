#!/bin/bash
# Run inside the prepared Debian lab VM.
set -x
ip netns exec lab16 netstat -s | sed -n '/^Icmp:/,/^Tcp:/p' 
