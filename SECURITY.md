# Security

AI Book Summary Vault is a single-user, self-hosted app. Its protection is one password (`APP_PASSWORD`) and HTTPS
from Caddy. When you run it on a server:

- always set `APP_PASSWORD` and a random `POSTGRES_PASSWORD`;
- use a domain so the connection is encrypted;
- keep it updated (`git pull && docker compose up -d --build`).

## Reporting a vulnerability

Please don't open a public issue. Use GitHub's private
[security advisory form](https://github.com/Yanivv77/ai-book-summary-vault/security/advisories/new) instead. I'll reply
as soon as I can.
