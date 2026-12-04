# Publicacao completa na Vercel com Services

O arquivo `vercel.json` configura dois servicos no mesmo deploy e dominio:

- `frontend`: Vite/React em `frontend/`, com fallback SPA para o React Router.
- `backend`: Flask em `backend/`, iniciado por `wsgi:app`.

As requisicoes `/api/...` vao para o Flask, preservando o prefixo `/api` usado nas
rotas da aplicacao. As demais requisicoes vao para o frontend.

## Configuracao do projeto

1. Importe o repositorio na Vercel com Root Directory na raiz (`./`).
2. Em **Settings > Build and Deployment > Framework Preset**, escolha **Services**.
   O recurso Services esta em beta e requer esse preset para compilar os dois servicos.
3. Mantenha `vercel.json` na raiz. Cada servico tem sua propria raiz, framework,
   dependencias e etapa de build; nao configure um Build Command global.
   Mantenha somente os servicos `backend` e `frontend`: nao adicione um servico
   Python extra com `root: "."`. As dependencias Python ficam em
   `backend/requirements.txt`; nao crie um `requirements.txt` na raiz usando
   `-r backend/requirements.txt`, pois o parser de requisitos da Vercel pode falhar
   ao processar esse include.
4. Use Python 3.12. Os arquivos `.python-version` da raiz e de `backend/` devem
   permanecer alinhados com o requisito `==3.12.*` do build Flask.
5. Cadastre as variaveis de ambiente em Production e Preview:

   - `FLASK_ENV=production`
   - `DATABASE_URL=postgresql+psycopg2://...` para PostgreSQL gerenciado
   - `SECRET_KEY` e `JWT_SECRET_KEY` fortes e independentes
   - `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USE_TLS`, `MAIL_USERNAME`, `MAIL_PASSWORD` e
     `MAIL_DEFAULT_SENDER` para confirmação de cadastro, recuperação de senha e envio de relatórios
   - `FRONTEND_BASE_URL=https://seu-projeto.vercel.app` (ajuste para o dominio proprio)
   - `EXPOSE_RESET_TOKEN=false`
   - `BACKUP_SCHEDULER_ENABLED=false`

   A integração Supabase/Vercel também sincroniza `POSTGRES_URL_NON_POOLING`,
   `POSTGRES_URL` e `POSTGRES_PRISMA_URL`. O backend reconhece esses nomes e, na
   Vercel, prioriza `POSTGRES_URL_NON_POOLING` (Session Pooler IPv4) sobre uma
   `DATABASE_URL` antiga. Confirme que a conexão está disponível no ambiente
   **Production** e faça um novo deploy para a Function receber as variáveis.

   O `wsgi.py` usa `/tmp` para a instancia, uploads e backups na Vercel, e desliga o
   agendador em thread. O frontend usa `/api` no mesmo dominio por padrao.

   O Supabase fornece o banco de dados, mas não configura automaticamente o SMTP
   usado pelo Flask. Configure essas variáveis com os dados de um provedor SMTP
   contratado/validado (por exemplo, SMTP de uma caixa de e-mail própria) e defina
   `FRONTEND_BASE_URL` para o domínio público HTTPS. Depois do deploy, o cadastro
   envia um link de confirmação com validade de 24 horas.

   Para enviar pela conta Gmail informada para o administrador, os valores são:

   ```text
   MAIL_SERVER=smtp.gmail.com
   MAIL_PORT=587
   MAIL_USE_TLS=true
   MAIL_USERNAME=claudionorpeixinhoweb@gmail.com
   MAIL_PASSWORD=<senha de app do Google>
   MAIL_DEFAULT_SENDER=FACTOR PRO <claudionorpeixinhoweb@gmail.com>
   ```

   Gere uma senha de app na Conta Google com a verificação em duas etapas ativa;
   não use a senha normal da conta. Cadastre-a somente no campo `MAIL_PASSWORD`
   das variáveis de ambiente da Vercel, nunca no repositório ou no chat.

6. Aplique primeiro todas as migrações ao Supabase usando uma conexão ao banco
   acessível pelo terminal. Na raiz do repositório, execute o script; ele já usa o
   host Session Pooler IPv4 informado e pedirá somente a senha do banco com entrada oculta.
   Se copiar outra connection string de **Supabase > Connect**, defina-a em
   `DATABASE_URL` antes de executar. A chave `sb_publishable_...` é para APIs públicas
   do cliente, não é uma URL nem uma credencial para migrar diretamente o PostgreSQL.
   O script muda para `backend/` antes de invocar
   Flask-Migrate. Isso faz o comando encontrar `backend/migrations` e usa a
   configuração local de desenvolvimento, sem exigir SMTP para migrar:

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\deploy\migrate-supabase.ps1
   ```

   O script imprime a revisão atual ao concluir. Deve ser `4e6f8a1b2c3d`. Só então
   execute `deploy/supabase-admin.sql` no SQL
   Editor. O erro `relation public.users does not exist` significa que essa etapa
   de migração ainda não foi aplicada; não crie apenas `users` manualmente, pois o
   restante das tabelas também é necessário para a aplicação.

   Atenção: o host direto informado antes continha o projeto `vfvodgyiupybsxayhcui`,
   mas os dados do Session Pooler informados depois identificam `mjbflorfedrcegmrnguw`.
   São projetos diferentes. O script usa agora o Session Pooler mais recente. Confirme
   que esse é o projeto correto e configure a `DATABASE_URL` do backend na Vercel para
   esse mesmo banco; não misture connection strings dos dois projetos.

   Alternativamente, após configurar todos os secrets de produção incluindo SMTP,
   use `FLASK_ENV=production` e execute `flask db upgrade` seguido de `flask seed`:

   ```powershell
   $env:PYTHONPATH = "backend"
   $env:FLASK_ENV = "production"
   $env:DATABASE_URL = "postgresql+psycopg2://..."
   python -m flask --app backend.wsgi db upgrade
   python -m flask --app backend.wsgi seed
   ```

   Configure `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `MASTER_ADMIN_EMAIL` e
   `MASTER_ADMIN_PASSWORD` antes de executar `seed`. Use senhas proprias. A Vercel nao
   executa migracoes nem seed automaticamente durante requests.

   Se preferir inserir a conta inicial diretamente no SQL Editor do Supabase,
   aplique primeiro as migrações e execute `deploy/supabase-admin.sql`. A senha
   inicial é exigida para troca no primeiro acesso; execute o script apenas uma vez,
   pois ele redefine a senha ao ser reexecutado.

7. Publique e confira `/api/health` e uma rota interna do React, como `/login`.

## Persistencia

PostgreSQL e SMTP precisam ser provedores externos. O sistema grava fotos, logotipo e
backups em disco; na Vercel, `/tmp` e efemero e nao e compartilhado entre execucoes.
O agendador de backup fica desligado. Para persistir anexos e backups, integre um
armazenamento de objetos e um processo de backup gerenciado antes de guardar dados reais.

O formato `services` e beta na Vercel. Se o preset **Services** nao estiver disponivel
na conta, este arquivo nao sera compilado como dois servicos; habilite esse preset ou
publique frontend e backend como projetos separados.
