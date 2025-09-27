docker compose down --rmi all
docker compose build --no-cache sensors
docker compose up -d

