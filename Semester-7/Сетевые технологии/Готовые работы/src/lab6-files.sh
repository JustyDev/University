#!/bin/bash
# Run inside the prepared Debian lab VM.
set -x
cd /opt/netlab/sandbox
mkdir -p source target
printf 'Network technologies, variant 16\n' > source/example.txt
cat source/example.txt
file source/example.txt
touch source/empty.txt
cp source/example.txt target/copy.txt
mv target/copy.txt target/moved.txt
rename 's/moved/renamed/' target/moved.txt
ls -l source target
rm source/empty.txt
ls source
