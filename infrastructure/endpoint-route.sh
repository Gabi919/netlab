#!/bin/sh
set -eu

if [ "${1:-}" = --router ]; then
    ip -4 route flush default
    shift
    exec "$@"
fi

: "${NETLAB_ADDRESS:?Adresa IPv4 a dispozitivului lipsește}"
: "${NETLAB_GATEWAY:?Gateway-ul dispozitivului lipsește}"

interface=$(ip -o -4 address show | awk -v expected="$NETLAB_ADDRESS" '
    { split($4, cidr, "/") }
    cidr[1] == expected {
        sub(/@.*/, "", $2)
        print $2
        exit
    }
')

if [ -z "$interface" ]; then
    printf 'NetLab: nu există o interfață cu adresa %s.\n' "$NETLAB_ADDRESS" >&2
    exit 1
fi

ip -4 route replace default via "$NETLAB_GATEWAY" dev "$interface"

# Compose passes a command for the PCs. Nginx runs this file as a startup hook.
if [ "$#" -gt 0 ]; then
    exec "$@"
fi
