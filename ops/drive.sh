#!/bin/sh
sh guest.sh
result=$?
if test -d /tmp/results; then
    tar cf /dev/vdc -C /tmp/results . || result=1
fi
sync
echo DONE-$result
poweroff -f
