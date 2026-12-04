# Build e deploy no Cloudflare Workers

O repositório mantém a aplicação Vite em `frontend/` e publica somente o conteúdo gerado
em `frontend/dist`.

## Workers Builds

Configure no painel do Worker `csp-factor-pro`, branch `main`:

- **Root directory:** `/`
- **Build command:** `npm run build:cloudflare`
- **Deploy command:** `npm run deploy:cloudflare`
- **Node.js:** versão compatível com Vite e Wrangler (22.x recomendado)
- **Cache:** limpe o cache de build antes do primeiro retry
- **Build variable:** opcionalmente `VITE_API_URL` terminando em `/api`

O script raiz usa `package-lock.json` próprio e declara o Wrangler em `devDependencies`.
O script `build:cloudflare` instala o frontend com `npm ci` no diretório `frontend/` e executa
`npm run build`; o script `deploy:cloudflare` repete o build antes de chamar o Wrangler.
Essa proteção evita que o deploy execute quando `frontend/dist` não existir.

Não use um deploy apenas com `npx wrangler deploy`; configure também o Build command.
A execução de `npm run deploy:cloudflare` garante que o build ocorre antes da leitura dos assets.

## API do backend

Por padrão o frontend usa `/api`. Use o mesmo domínio com proxy/rewrite Cloudflare para o
backend Render ou configure `VITE_API_URL=https://seu-backend.onrender.com/api`. A variável
é aplicada durante o `vite build`, não em runtime. Configure CORS no backend para o domínio
do Worker e mantenha HTTPS em ambos os lados.

## Wrangler

`wrangler.jsonc` contém:

```json
{
  "assets": {
    "directory": "./frontend/dist",
    "not_found_handling": "single-page-application"
  }
}
```

Nunca commit `frontend/dist`: ele é gerado no pipeline e já está em `.gitignore`.

## Verificação esperada

Um retry bem-sucedido deve mostrar:

1. instalação da raiz com lockfile;
2. `npm ci` em `frontend/`;
3. `vite build` e criação de `frontend/dist/index.html`;
4. Wrangler encontrando `frontend/dist` e lendo os assets;
5. deploy concluído.
