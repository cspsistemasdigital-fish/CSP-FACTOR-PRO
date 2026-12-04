# Build e deploy no Cloudflare Workers

O Worker publica o frontend React/Vite como assets estaticos. A API Flask precisa
continuar em um backend Python publico, como Render, com PostgreSQL. Cloudflare
Workers nao executa este backend Flask.

## Configuracao do Workers Builds

No Worker `csp-factor-pro`, branch `main`, configure:

- Root directory: `/`
- Build command: `npm run build:cloudflare`
- Deploy command: `npm run deploy:cloudflare`
- Node.js: 22.x

O `package-lock.json` da raiz precisa permanecer sincronizado com `package.json`.
Ele e intencionalmente sem dependencias: a instalacao automatica da raiz nao baixa
Wrangler antes do build. O frontend e instalado de forma reprodutivel pelo lockfile
`frontend/package-lock.json`. O deploy roda Wrangler uma vez, sem repetir o build.

Nao use `npx wrangler deploy` como Build command. O build precisa terminar antes da
publicacao para criar `frontend/dist`, configurado como diretorio de assets no Wrangler.

## API Flask

Configure `VITE_API_URL` nas variaveis de build com a URL publica da API, terminando
em `/api`, por exemplo `https://seu-backend.onrender.com/api`. Sem essa variavel, o
frontend tenta `/api` no dominio do Worker, que so funciona se houver um proxy
configurado para a API. No backend, inclua o dominio do Worker em `CORS_ORIGINS` e
use HTTPS nos dois dominios.

Um deploy estatico no Cloudflare nao migra nem hospeda a API, banco, uploads ou backups.

## Wrangler

`wrangler.jsonc` usa `frontend/dist` e fallback SPA para rotas do React. Nao versione
`frontend/dist`; o pipeline gera essa pasta.

## Diagnostico rapido

- Se a instalacao automatica falhar, verifique se o lockfile raiz e o `package.json`
  estao commitados juntos e sincronizados.
- Se o build reclamar de dependencias do frontend, confirme que `frontend/package-lock.json`
  esta no Git e que o comando de build esta definido na raiz `/`.
- Se o deploy nao encontrar assets, confirme que o build criou `frontend/dist/index.html`
  e que o Deploy command e `npm run deploy:cloudflare`.
- Depois de alterar esses comandos, limpe o cache de build no primeiro retry.
