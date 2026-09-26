#!/bin/bash

set -e

CONTAINER_NAME="gitlab_8023"
IMAGE_NAME="gitlab-populated-final-port8023"
PORT="8023"

SERVER_IP="${REMOTE_HOST}"
EXTERNAL_URL="http://${SERVER_IP}:${PORT}"

echo "========================================"
echo "  GitLab Docker Reset Script"
echo "========================================"
echo "Server IP: ${SERVER_IP}"
echo "URL: ${EXTERNAL_URL}"
echo ""

echo "[1/6] Stopping and removing existing container..."
docker stop ${CONTAINER_NAME} 2>/dev/null || true
docker rm ${CONTAINER_NAME} 2>/dev/null || true

echo "[2/6] Starting new container..."
docker run --name ${CONTAINER_NAME} -d -p ${PORT}:${PORT} ${IMAGE_NAME} /opt/gitlab/embedded/bin/runsvdir-start

echo "[3/6] Waiting for container to start..."
sleep 10

echo "[4/6] Configuring external_url..."
docker exec ${CONTAINER_NAME} sed -i "s|^external_url.*|external_url '${EXTERNAL_URL}'|" /etc/gitlab/gitlab.rb

echo "[5/6] Configuring Puma parameters..."

docker exec ${CONTAINER_NAME} cp /etc/gitlab/gitlab.rb /etc/gitlab/gitlab.rb.backup

docker exec ${CONTAINER_NAME} bash -c "
sed -i '/^unicorn\[/d' /etc/gitlab/gitlab.rb
sed -i '/^[^#]*unicorn\[/s/^/# /' /etc/gitlab/gitlab.rb

if ! grep -q \"^puma\['worker_timeout'\]\" /etc/gitlab/gitlab.rb; then
    echo \"\" >> /etc/gitlab/gitlab.rb
    echo \"# Puma performance config\" >> /etc/gitlab/gitlab.rb
    echo \"puma['worker_timeout'] = 90\" >> /etc/gitlab/gitlab.rb
    echo \"puma['worker_processes'] = 2\" >> /etc/gitlab/gitlab.rb
fi
"

echo "Applied config:"
docker exec ${CONTAINER_NAME} grep "^puma\[" /etc/gitlab/gitlab.rb || echo "  puma['worker_timeout'] = 90"

echo "[6/6] Applying configuration (this takes a few minutes)..."
docker exec ${CONTAINER_NAME} gitlab-ctl reconfigure

echo ""
echo "========================================"
echo "  GitLab reset complete!"
echo "========================================"
echo "URL: ${EXTERNAL_URL}"
echo ""
echo "Config summary:"
echo "  - External URL: ${EXTERNAL_URL}"
echo "  - Puma worker_timeout: 90s"
echo "  - Puma worker_processes: 2"
echo ""
echo "Verify:"
echo "  curl http://${SERVER_IP}:${PORT}"
sleep 45
