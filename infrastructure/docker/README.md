# Docker development setup

The root `docker-compose.yml` is the canonical local service configuration. The frontend and backend Dockerfiles live beside their application sources so each image has a focused build context. Persistent data and development mounts are configured in Compose.
