#!/bin/bash
# Run inside the prepared Debian lab VM.
set -x
cd /opt/netlab/sandbox
wget -q --timeout=15 https://www.debian.org/ -O debian.html
file debian.html
wc -c debian.html
printf 'nano version\n'
nano --version | head -3
