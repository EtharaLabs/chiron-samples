#!/bin/bash
set -e
/usr/sbin/nginx -c /app/docker/config/nginx-docker.conf &
exec ./start_argus.sh
