# ExamPortal

## Environment configuration

Copy `backend/.env.example` to `backend/.env` and `ai-service/.env.example` to
`ai-service/.env`, then replace every `replace-with-...` value with a generated
secret. Use the same `FACE_AI_SERVICE_TOKEN` in both files. The `.env` files
are ignored by Git; do not commit them.

For deployments, inject these variables through the hosting platform's secret
manager or runtime environment. Do not pass secrets as Docker build arguments
or bake them into image layers. Both service `.dockerignore` files exclude
`.env` files from the build context.

Django's SSL redirect, secure session/CSRF cookies, and HSTS are enabled in
`backend/config/settings.py`. Deploy behind a correctly configured HTTPS
reverse proxy that forwards `X-Forwarded-Proto: https`; set the production
host, CORS, and CSRF trusted origins in the environment. The example uses
production-oriented HTTPS URLs. For local HTTP development, use local origins
and set `DJANGO_SECURE_SSL_REDIRECT`, `DJANGO_SESSION_COOKIE_SECURE`, and
`DJANGO_CSRF_COOKIE_SECURE` to `False`. Keep all three enabled in production.