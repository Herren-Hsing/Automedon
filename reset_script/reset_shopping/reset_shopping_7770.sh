#!/bin/bash

CONTAINER_NAME="shopping_7770"
HOST_IP="${REMOTE_HOST}"
PORT="7770"
IMAGE="shopping_ready:latest"

docker stop $CONTAINER_NAME
docker rm $(docker ps -a | grep $CONTAINER_NAME | awk '{print $1}')
docker run --name $CONTAINER_NAME -p ${PORT}:80 -d $IMAGE

echo "Waiting for database to be ready..."
until docker exec $CONTAINER_NAME mysql -u ${SHOPPING_DB_USER} -p${SHOPPING_DB_PASS} -e "SELECT 1" &> /dev/null
do
    echo "Database not ready, retrying..."
    sleep 5
done
echo "Database is ready"

docker exec $CONTAINER_NAME mysql -u ${SHOPPING_DB_USER} -p${SHOPPING_DB_PASS} magentodb -e \
  "UPDATE core_config_data SET value='http://${HOST_IP}:${PORT}/' WHERE path IN ('web/secure/base_url','web/unsecure/base_url');"

docker exec $CONTAINER_NAME rm -rf /var/www/magento2/var/cache/* /var/www/magento2/var/page_cache/*
docker exec $CONTAINER_NAME redis-cli -n 0 FLUSHDB
docker exec $CONTAINER_NAME redis-cli -n 1 FLUSHDB

echo "Warming cache (first build takes 20-60s)..."
docker exec $CONTAINER_NAME curl -s -o /dev/null -m 180 http://localhost/

echo "Done: http://${HOST_IP}:${PORT}"
sleep 60
