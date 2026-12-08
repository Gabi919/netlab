FROM alpine:3.24.4

RUN apk add --no-cache ca-certificates curl iproute2 iputils-ping traceroute
COPY --chmod=755 endpoint-route.sh /usr/local/bin/netlab-route
