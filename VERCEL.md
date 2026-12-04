# Publicacao completa na Vercel

Este repositorio publica o React como arquivos estaticos na CDN da Vercel e executa
a aplicacao Flask em uma Vercel Function Python. As rotas do frontend, da API, dos
relatorios e da autenticacao usam o mesmo dominio.

## Configuracao do projeto

1. Importe o repositorio na Vercel com Root Directory na raiz (`./`).
2. Mantenha o Build Command definido pelo `vercel.json` (`npm run build:vercel`).
   O script instala o frontend pelo lockfile, gera `frontend/dist` e prepara os assets
   na pasta CDN `public/`.
3. Defina Python 3.11 (arquivo `.python-version`).
4. Cadastre as variaveis de ambiente em Production e Preview:

   - `FLASK_ENV=production`
   - `DATABASE_URL=postgresql+psycopg2://...` para PostgreSQL gerenciado
   - `SECRET_KEY` e `JWT_SECRET_KEY` fortes e independentes
   - `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USE_TLS`, `MAIL_USERNAME`, `MAIL_PASSWORD` e
     `MAIL_DEFAULT_SENDER` para recuperacao de senha e envio de relatorios
   - `FRONTEND_BASE_URL=https://seu-projeto.vercel.app` (ajuste para o dominio proprio)
   - `EXPOSE_RESET_TOKEN=false`
   - `BACKUP_SCHEDULER_ENABLED=false`

   O entry point usa `/tmp` para arquivos temporarios se `FLASK_INSTANCE_PATH`,
   `UPLOAD_FOLDER` ou `BACKUP_FOLDER` nao forem definidos.

5. Aplique as migracoes e crie o administrador uma vez, usando as mesmas variaveis
   da Vercel e uma conexao do banco acessivel a partir do seu terminal:

   ```powershell
   $env:PYTHONPATH = "backend"
   $env:FLASK_ENV = "production"
   $env:DATABASE_URL = "postgresql+psycopg2://..."
   python -m flask --app backend.wsgi db upgrade
   python -m flask --app backend.wsgi seed
   ```

   Configure `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `MASTER_ADMIN_EMAIL` e
   `MASTER_ADMIN_PASSWORD` antes de executar `seed`. Use senhas proprias; nao use
   as credenciais locais de desenvolvimento.

6. Publique e confira `/api/health`. A Vercel nao executa migracoes nem `flask seed`
   automaticamente durante requests.

## Limites operacionais

PostgreSQL e SMTP precisam ser provedores externos. O sistema atual grava fotos/logo
e backups em disco; na Vercel, `/tmp` e efemero e nao compartilhado entre execucoes.
Assim, uploads e backups locais nao sao armazenamento duravel, e o agendador de backup
fica desligado. Para usar esses recursos com persistencia, configure armazenamento de
objetos externo e um processo de backup gerenciado antes de guardar dados reais.

Tambem nao rode `pg_dump` de dentro da Function: migracoes, seed e backup devem ser
operacoes administrativas executadas fora das requisicoes web.
