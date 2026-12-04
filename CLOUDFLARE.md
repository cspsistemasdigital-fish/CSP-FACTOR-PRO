# Build e deploy no Cloudflare Workers

O repositório mantém a aplicação Vite em `frontend/`. A configuração Wrangler fica na
raiz para que Workers Builds possa encontrá-la automaticamente; os assets são lidos de
`frontend/dist` depois que o build do Vite termina.

## Workers Builds

Configure o projeto no Cloudflare Workers Builds com:

- **Root directory:** `/`
- **Build command:** deixe vazio (o deploy abaixo compila o frontend antes do Wrangler)
- **Deploy command:** `npm run deploy:cloudflare`
- **Branch:** `main`

O `npm clean-install` automático da raiz usa `package.json` e `package-lock.json`
versionados na raiz. O comando de deploy executa `build:cloudflare`, que instala as
dependências frontend de forma travada a partir de `frontend/package-lock.json`, executa
`vite build` e grava o resultado em `frontend/dist`. Só depois disso ele chama Wrangler,
que usa `wrangler.jsonc` e publica o diretório com fallback SPA. Assim, mesmo que o painel
não execute um build command separado, Wrangler não será chamado antes do build Vite.

Também é possível configurar **Build command** como `npm run build:cloudflare` para
visualizar o build como etapa separada; nesse caso, o deploy repetirá o build como uma
verificação deliberada de que os assets existem antes de publicar.

O diretório `frontend/dist` é gerado, ignorado pelo Git, e não deve ser commitado.

## Validar

Um deploy bem-sucedido precisa mostrar no log, nesta ordem:

1. `npm clean-install` da raiz concluído;
2. instalação de dependências em `frontend` e `vite build` concluídos;
3. Wrangler lendo assets de `/opt/buildhome/repo/frontend/dist` e concluindo o deploy.

Não temos acesso aos logs/configuração do painel Cloudflare pelo repositório. Após o commit,
Workers Builds deve iniciar o deploy automaticamente se a integração Git estiver ativa;
se não iniciar, use **Deployments → Retry deployment** no painel. Envie o log do novo
build para diagnosticar qualquer erro posterior.

## Observação de runtime

Este deploy publica o frontend estático em Workers. A API Flask não é executada no Worker.
O app faz chamadas relativas a `/api`; portanto, configure um proxy/roteamento no Cloudflare
para encaminhar `/api/*` ao backend hospedado (por exemplo, no Render), ou publique frontend
e API sob o mesmo domínio. Sem isso o build pode passar, mas login e demais chamadas API
não funcionarão.
