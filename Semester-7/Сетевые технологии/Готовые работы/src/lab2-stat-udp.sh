#!/bin/bash
# Run inside the prepared Debian lab VM.
set -x
ip netns exec lab16 netstat -su | sed -n '/^Udp:/,/^UdpLite:/p' 
