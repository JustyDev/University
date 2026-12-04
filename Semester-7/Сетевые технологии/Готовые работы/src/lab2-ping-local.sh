#!/bin/bash
# Run inside the prepared Debian lab VM.
set -x
ip netns exec lab16 ping -c 3 -W 1 127.0.0.1
ip netns exec lab16 ping -c 5 -s 64 -W 1 192.0.2.1
ip netns exec lab16 ping -c 3 -W 1 1.1.1.1
