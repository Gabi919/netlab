#!/usr/bin/env bash
set -euo pipefail

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
compose=(docker compose --project-name netlab --file "$root/infrastructure/compose.yaml")
pc2_ip=192.168.10.20
router_ip=192.168.10.254
server_ip=192.168.20.10
restore_services=()

fail() {
    printf 'EȘEC: %s\n' "$*" >&2
    exit 1
}

restore() {
    if (( ${#restore_services[@]} )); then
        "${compose[@]}" start "${restore_services[@]}" ||
            printf 'Nu am putut reporni serviciile: %s\n' "${restore_services[*]}" >&2
    fi
}

trap restore EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

pc1() {
    "${compose[@]}" exec -T -e LC_ALL=C pc1 "$@"
}

wait_for_http() {
    local attempt status
    for ((attempt = 1; attempt <= 10; attempt++)); do
        if status=$(pc1 curl --noproxy '*' --silent --max-time 2 --output /dev/null \
            --write-out '%{http_code}' "http://$server_ip/") && [[ $status == 200 ]]; then
            printf 'HTTP PC1 → SRV1: %s\n' "$status"
            return
        fi
        sleep 1
    done
    fail "SRV1 nu a răspuns cu HTTP 200 din PC1."
}

ping_four() {
    local target=$1 output
    printf 'Ping PC1 → %s\n' "$target"
    if ! output=$(pc1 ping -n -c 4 -W 1 -w 8 "$target"); then
        printf '%s\n' "$output"
        fail "Ping către $target a eșuat."
    fi
    printf '%s\n' "$output"
    [[ $output == *"4 packets transmitted, 4 received,"* ]] ||
        fail "Sunt necesare patru răspunsuri de la $target."
}

expect_route() {
    local service=$1 gateway=$2 output
    output=$("${compose[@]}" exec -T "$service" ip -4 route show default)
    [[ $output == "default via $gateway dev "* && $output != *$'\n'* ]] ||
        fail "$service nu are ruta implicită așteptată prin $gateway."
}

expect_no_uplink() {
    local routes
    routes=$("${compose[@]}" exec -T r1 ip -4 route show default)
    [[ -z $routes ]] || fail "R1 are o rută IPv4 implicită spre exterior."
}

wait_for_http
expect_no_uplink
expect_route pc1 "$router_ip"
expect_route pc2 "$router_ip"
expect_route srv1 192.168.20.254
[[ $("${compose[@]}" exec -T r1 cat /proc/sys/net/ipv4/ip_forward) == 1 ]] ||
    fail "Forwarding IPv4 inactiv pe R1."

ping_four "$pc2_ip"
ping_four "$server_ip"

trace=$(pc1 traceroute -n -q 1 -w 1 -m 8 "$server_ip")
printf '%s\n' "$trace"
first_hop=$(awk '$1 == 1 { print $2; exit }' <<< "$trace")
second_hop=$(awk '$1 == 2 { print $2; exit }' <<< "$trace")
[[ $first_hop == "$router_ip" && $second_hop == "$server_ip" ]] ||
    fail "Traseul așteptat este PC1 → R1 → SRV1."

printf '\nVerific întreruperea legăturii cu R1 oprit.\n'
restore_services=(r1)
"${compose[@]}" stop r1
outage_status=0
pc1 ping -n -c 1 -W 1 -w 3 "$server_ip" || outage_status=$?
[[ $outage_status == 1 ]] || fail "Se aștepta lipsa unui răspuns Ping cu R1 oprit."
ping_four "$pc2_ip"

"${compose[@]}" start r1
restore_services=()
wait_for_http
ping_four "$server_ip"

printf '\nVerific rutele după oprirea și pornirea laboratorului.\n'
restore_services=(pc1 pc2 r1 srv1)
"${compose[@]}" stop
"${compose[@]}" start
restore_services=()
wait_for_http
expect_no_uplink
expect_route pc1 "$router_ip"
expect_route pc2 "$router_ip"
expect_route srv1 192.168.20.254
ping_four "$pc2_ip"
ping_four "$server_ip"

printf '\nVerificările de infrastructură au trecut.\n'
