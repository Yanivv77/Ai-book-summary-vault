# Deploy AI Book Summary Vault on your own server

This guide takes a fresh Ubuntu server to a running, password-protected AI Book Summary Vault with HTTPS. It takes
about 15 minutes. Commands are run on the server over SSH.

**You need**

- A Linux server with **2 vCPU and 2 GB RAM** or more, and ~10 GB of disk. Examples: Hostinger KVM 2,
  Hetzner CX22, a DigitalOcean 2 GB droplet. Ubuntu 22.04 or 24.04 is assumed below.
- Optional but recommended: a domain or subdomain you can add a DNS record to (for HTTPS).

## 1. Install Docker

```bash
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER   # then log out and back in, so `docker` works without sudo
docker compose version          # should print v2.x or newer
```

## 2. Point your domain at the server

At your DNS provider, add an **A record**: name `books` (or `@` for the bare domain), value = the server's
public IPv4 address. Check it with `ping books.example.com` from your computer; it can take a few minutes.

No domain? Skip this step and see [Without a domain](#without-a-domain).

## 3. Open the firewall

Ports 80 and 443 must be reachable (80 is also needed to get the certificate).

```bash
sudo ufw allow OpenSSH
sudo ufw allow 80,443/tcp
sudo ufw allow 443/udp
sudo ufw enable
```

Some providers (Hostinger, Hetzner, AWS…) also have a firewall in their web panel: allow 80 and 443 there too.

## 4. Get AI Book Summary Vault and configure it

```bash
git clone https://github.com/Yanivv77/ai-book-summary-vault.git
cd ai-book-summary-vault
cp .env.example .env
nano .env
```

Set at least these three lines:

```ini
DOMAIN=books.example.com
APP_PASSWORD=a-long-password-you-will-remember
POSTGRES_PASSWORD=GenerateSomethingRandom123
```

To generate a database password: `openssl rand -hex 16`. Add `ANTHROPIC_API_KEY=...` if you want the
plain-English rewrite. Save with Ctrl+O, Enter, Ctrl+X.

## 5. Start it

```bash
docker compose up -d --build
```

The first build takes a few minutes. Then:

```bash
docker compose ps        # db, api and web should be "Up" (healthy)
docker compose logs -f   # Ctrl+C to stop following
```

Open `https://books.example.com`, sign in with `APP_PASSWORD`, and add a book. The first book also
downloads the embedding model (~200 MB) once.

Everything restarts by itself after a reboot (`restart: unless-stopped`).

## Updating

```bash
cd ai-book-summary-vault
git pull
docker compose up -d --build
```

Database migrations run automatically when the API starts. Your books are kept.

## Backups

Your data is the database plus the uploaded files. Run these from the `ai-book-summary-vault` folder:

```bash
mkdir -p ~/backups
# database
docker compose exec -T db pg_dump -U books -Fc books > ~/backups/ai-book-summary-vault-$(date +%F).dump
# uploaded files
docker compose run --rm --no-deps -v ~/backups:/backup api \
  tar czf /backup/uploads-$(date +%F).tgz -C /data/storage .
```

Copy `~/backups` somewhere else (your computer, object storage) from time to time. To run it daily, put both
commands in a script and add it to `crontab -e`, e.g. `0 3 * * * /home/you/backup-ai-book-summary-vault.sh`.

### Restore

```bash
docker compose up -d db
docker compose exec -T db pg_restore -U books -d books --clean --if-exists < ~/backups/ai-book-summary-vault-2026-01-31.dump
docker compose run --rm --no-deps -v ~/backups:/backup api \
  tar xzf /backup/uploads-2026-01-31.tgz -C /data/storage
docker compose up -d
```

## Without a domain

Set `DOMAIN=http://` in `.env` and open `http://<server-ip>`. This works, but the connection is not
encrypted, so your password travels in plain text. Prefer a (sub)domain, or a free one from a dynamic-DNS
service such as DuckDNS, so Caddy can get a certificate.

## Running next to other websites

If something else already uses ports 80/443 on the server (nginx, another Caddy, Traefik):

1. In `.env` set `DOMAIN=http://`, `HTTP_PORT=8080` and `HTTPS_PORT=8443`.
2. In your existing proxy, forward `books.example.com` to `http://127.0.0.1:8080` and let it handle HTTPS.

## Troubleshooting

| Symptom | What to check |
| ------- | ------------- |
| Browser says the site can't be reached | `docker compose ps`; firewall (step 3), including the provider's panel |
| Certificate error / no HTTPS | DNS must point at this server **before** the first start; check `docker compose logs web`. After fixing DNS: `docker compose restart web` |
| "Processing failed" on a book | `docker compose logs api`. Scanned PDFs (images only) can't be read |
| Processing is slow | Normal for big books on 2 vCPUs (a few minutes). The first book also downloads the model |
| Server runs out of memory | Use 2 GB RAM or more, or add swap: `sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile` |
| Forgot the password | Change `APP_PASSWORD` in `.env`, then `docker compose up -d` (this signs everyone out) |
| Changed `POSTGRES_PASSWORD` after the first start | The database keeps its first password. Put the old one back in `.env`, or reset (deletes all data): `docker compose down -v` |
