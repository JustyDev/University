#!/bin/bash
# Run inside the prepared Debian lab VM.
set -x
for address in 167.130.147.180 90.221.146.229 20.39.173.210; do
  ip netns exec lab16 ping -c 3 -W 1 "$address"
done
