#!/bin/bash

# Define variables
CONTAINER_NAME="forum_9999"

docker stop -t 30 $CONTAINER_NAME 2>/dev/null || true
docker rm -f $CONTAINER_NAME 2>/dev/null || true
docker run --name $CONTAINER_NAME -p 9999:80 -e RATELIMIT_WHITELIST=0.0.0.0/0,::/0 -d postmill-populated-exposed-withimg
echo "Waiting for container to be ready..."
for i in $(seq 1 150); do
    if docker logs $CONTAINER_NAME 2>&1 | grep -q "ready to accept"; then
        echo "Container is ready."
        break
    fi
    sleep 2
done