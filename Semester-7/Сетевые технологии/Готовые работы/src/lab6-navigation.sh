#!/bin/bash
# Run inside the prepared Debian lab VM.
set -x
cd /opt/netlab/sandbox
pwd
alias ll='ls -alF'
shopt -s expand_aliases
ll
history -s 'pwd'
history -s 'ls -alF'
history
MANPAGER=cat man pwd | head -12
whatis pwd
