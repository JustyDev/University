#!/bin/bash
# Run inside the prepared Debian lab VM.
set -x
cd /opt/netlab/sandbox
sudo chmod 640 permissions.txt
stat -c '%a %U:%G %n' permissions.txt
sudo chown nobody:nogroup permissions.txt
stat -c '%a %U:%G %n' permissions.txt
sudo su -c 'id -u'
sudo gksudo 2>&1
printf 'id -u\nsudo !!\nexit\n' | bash --noprofile --norc -i 2>&1 | tail -10
