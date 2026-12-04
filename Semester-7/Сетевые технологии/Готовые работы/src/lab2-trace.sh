#!/bin/bash
# Run inside the prepared Debian lab VM.
set -x
for address in 167.130.147.180 90.221.146.229 20.39.173.210; do
  echo "Destination: $address"
  ip netns exec lab16 timeout 15 traceroute -n -m 8 -q 1 -w 1 "$address"
done
ip netns exec lab16 mtr -n -r -c 2 -m 5 1.1.1.1
