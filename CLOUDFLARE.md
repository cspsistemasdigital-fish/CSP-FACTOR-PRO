# Build e deploy no Cloudflare Workers

O repositório mantém a aplicação Vite em `frontend/`. A configuração Wrangler fica na
raiz e publica **somente** os arquivos compilados em `frontend/dist` (não os fontes React).

## Configuração obrigatória no painel Workers Builds

Para o Worker `csp-factor-pro`, branch `main`, configure:

- **Root directory:** `/`
- **Build command:** `npm run build:cloudflare`
- **Deploy command:** `npx --yes wrangler@4.171.0 deploy`
- **Environment variables (build):** opcionalmente `VITE_API_URL`, conforme abaixo.

O Cloudflare instala automaticamente o pacote npm da raiz (`npm clean-install`). É esperado
que essa etapa diga que atualizou 1 pacote: a raiz é apenas o script de orquestração, sem
dependências. O build real roda em `frontend/`, onde `frontend/package.json` e o lockfile
completo declaram React, Vite e demais dependências. `npm run build:cloudflare` executa:

```sh
npm --prefix frontend ci && npm --prefix frontend run build
```

Isso gera `frontend/dist`; em seguida o comando de deploy executa Wrangler a partir da raiz,
que lê `wrangler.jsonc` e publica o caminho `./frontend/dist`, com fallback de SPA para rotas
React. **Não deixe Build command vazio**: o `deploy_command` sozinho não deve ser responsável
por compilar os assets.

Depois de salvar a configuração, limpe o build cache do trigger no painel Cloudflare e use
**Retry build** no deployment que falhou (ou faça um novo push). A integração/painel não pode
ser alterada por um commit do repositório; esses campos precisam ser salvos no Cloudflare.

## API do backend

Por padrão, o frontend usa `VITE_API_URL=/api`, portanto espera que `/api/*` no mesmo domínio
seja encaminhado ao backend Flask, por exemplo via roteamento/proxy Cloudflare para o serviço
Render. Se o endpoint do backend for diferente, configure `VITE_API_URL` nas variáveis de
ambiente de build como uma URL base que termina em `/api` (por exemplo
`https://api.seudominio.com/api`) e configure CORS/credenciais no backend para o domínio
frontend. Para login baseado em cookie, prefira proxy sob o mesmo domínio; cookies entre
sites podem ser bloqueados pelo navegador.

## Verificação do build

Confirme no log, nesta ordem:

1. etapa automática `npm clean-install` da raiz concluída;
2. `npm ci` no frontend concluído;
3. `vite build` conclui e cria `frontend/dist/index.html` e os bundles;
4. Wrangler lê assets de `/opt/buildhome/repo/frontend/dist` e finaliza o deploy.

`frontend/dist` é saída gerada, está ignorada pelo Git e não deve ser commitada. O
`frontend/package-lock.json` versionado corresponde ao `frontend/package.json`; execute
`npm ci` em `frontend/` localmente para detectar divergências antes de publicar.

Workers Builds não oferece logs/configuração do painel através deste repositório. Se o retry
falhar, compartilhe o log desde a etapa de instalação até a saída do Wrangler.
