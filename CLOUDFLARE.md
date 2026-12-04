# Build e deploy no Cloudflare Workers

O Worker publica o frontend React/Vite como assets estaticos. A API Flask precisa
continuar em um backend Python publico, como Render, com PostgreSQL. Cloudflare
Workers nao executa este backend Flask.

## Configuracao do Workers Builds

No Worker `csp-factor-pro`, branch `main`, configure:

- Root directory: `/`
- Build command: deixe em branco (opcional)
- Deploy command: `npm run deploy:cloudflare`
- Node.js: 22.x

O comando de deploy e autocontido: instala o frontend pelo lockfile
`frontend/package-lock.json`, compila para `frontend/dist` e so entao executa o
Wrangler. Deixe o Build command vazio para que o build nao seja repetido em outra
etapa do Workers Builds. A instalacao automatica da raiz usa um `package-lock.json`
minimo e sincronizado com `package.json`; o Wrangler e obtido no comando de deploy.

Nao substitua o Deploy command por `npx wrangler deploy`: sem o script, o Wrangler
pode procurar `frontend/dist` antes de ele ter sido criado. O script verifica o build
antes de publicar os assets.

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
