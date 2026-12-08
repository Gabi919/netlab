FROM nginx:1.30.8-alpine3.24

RUN apk add --no-cache ca-certificates curl iproute2 iputils-ping traceroute
COPY --chmod=755 endpoint-route.sh /docker-entrypoint.d/20-netlab-network.sh
COPY server/index.html /usr/share/nginx/html/index.html
