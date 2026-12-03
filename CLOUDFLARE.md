# Publicar o frontend no Cloudflare Pages

Este repositório é um monorepo: o `package.json` da aplicação React/Vite fica em
`frontend/`, não na raiz. O `package.json` da raiz existe para que o instalador
automático do Cloudflare encontre um projeto npm e para encaminhar o build ao frontend.

Configure o projeto Cloudflare Pages assim:

- **Root directory (advanced):** `/` (raiz do repositório)
- **Build command:** `npm run build:cloudflare`
- **Build output directory:** `frontend/dist`
- **Framework preset:** `None` (ou Vite, se o painel aceitar o comando e diretório acima)

O script instala as dependências usando `frontend/package-lock.json` e executa o build
Vite. Para repetir manualmente no diretório local, execute na raiz:

```sh
npm run build:cloudflare
```

Atenção: Pages publica apenas o frontend estático. A API Flask deste projeto precisa
continuar hospedada em um serviço backend (por exemplo, o serviço Render); a publicação
estática não substitui nem cria o backend.
