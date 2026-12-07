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
    - `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USE_TLS`, `MAIL_USE_SSL`, `MAIL_USERNAME`, `MAIL_PASSWORD` e
     `MAIL_DEFAULT_SENDER` para confirmação de cadastro, recuperação de senha e envio de relatórios
   - `FRONTEND_BASE_URL=https://seu-projeto.vercel.app` (ajuste para o dominio proprio)
   - `EXPOSE_RESET_TOKEN=false`
   - `BACKUP_SCHEDULER_ENABLED=false`
   - `CRON_SECRET` com um valor aleatÃ³rio forte (para proteger o backup automÃ¡tico)

   A integração Supabase/Vercel sincroniza `POSTGRES_URL`,
   `POSTGRES_PRISMA_URL` e `POSTGRES_URL_NON_POOLING`. O backend usa primeiro
   `POSTGRES_URL` na Vercel, que é a conexão agrupada indicada para as Functions;
   `POSTGRES_PRISMA_URL` e a URL sem pool ficam como alternativas. Variáveis da
   integração têm precedência sobre uma `DATABASE_URL` antiga. Confirme que a
   integração está conectada ao projeto Vercel correto e que as variáveis estão
   habilitadas em **Production**. Depois de alterá-las, faça um novo deploy.
   Se a conexão da integração estiver com prefixo customizado, o backend também
   reconhece `SUPABASE_POSTGRES_URL`, `SUPABASE_POSTGRES_PRISMA_URL` e
   `SUPABASE_POSTGRES_URL_NON_POOLING`. Na URL Prisma, remove o parâmetro
   `pgbouncer=true`, que não é uma opção do driver psycopg2.

   Se configurar manualmente, use a URL de conexão PostgreSQL fornecida pelo
   Supabase/Vercel em `POSTGRES_URL` (não use a chave `SUPABASE_PUBLISHABLE_KEY` nem
   `SUPABASE_SECRET_KEY` como URL de banco). Não coloque connection strings ou senhas
   no código, no Git ou em mensagens; cadastre-as como variáveis secretas na Vercel.

   O `wsgi.py` usa `/tmp` para a instancia, uploads e backups na Vercel, e desliga o
   agendador em thread. O Cron da Vercel chama `/api/settings/backup/cron` todos os
   dias Ã s 06:00 UTC (aproximadamente 03:00 em BrasÃ­lia); a rota exige o secret
   `CRON_SECRET`. O backup enviado por e-mail Ã© a cÃ³pia persistente fora do `/tmp`.
   Sem `CRON_SECRET`, apenas os backups manuais funcionam. Functions da Vercel limitam
   request e response a 4,5 MB: importacoes e exportacoes JSON/XLSX diretas sao
   limitadas a 4 MB por arquivo; exportacoes incluem tabelas, sem anexos. ZIPs maiores precisam de e-mail ou armazenamento de objetos.
   O frontend usa `/api` no mesmo dominio por padrao.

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
    MAIL_USE_SSL=false
   MAIL_USERNAME=claudionorpeixinhoweb@gmail.com
    MAIL_PASSWORD=<senha de app do Google, sem espaços>
   MAIL_DEFAULT_SENDER=FACTOR PRO <claudionorpeixinhoweb@gmail.com>
   ```

   Gere uma senha de app na Conta Google com a verificação em duas etapas ativa;
   não use a senha normal da conta. Cadastre-a somente no campo `MAIL_PASSWORD`
   das variáveis de ambiente da Vercel, nunca no repositório ou no chat.
    Alternativamente, Gmail aceita `MAIL_PORT=465` com `MAIL_USE_SSL=true` e
    `MAIL_USE_TLS=false`. Ao mudar as variáveis, faça um novo deploy.

6. Aplique primeiro todas as migrações ao Supabase usando uma conexão ao banco
   acessível pelo terminal. Na raiz do repositório, execute o script; ele usa o
   Session Pooler do projeto e pedirá somente a senha do banco com entrada oculta.
   Se copiar outra connection string de **Supabase > Connect**, defina-a em
   `DATABASE_URL` antes de executar. A chave `sb_publishable_...` é para APIs públicas
   do cliente, não é uma URL nem uma credencial para migrar diretamente o PostgreSQL.
   **Não execute `supabase_schema.sql` para este backend Flask.** Esse arquivo cria
   uma estrutura alternativa com Supabase Auth (`profiles`, chaves UUID e RLS),
   incompatível com as tabelas e migrações Alembic usadas pelo Flask (`users`, IDs
   inteiros e Flask-JWT). Se esse SQL já foi executado, pare aqui e confira o schema
   existente antes de tentar novas migrações; não apague tabelas nem use `stamp`.
   Se o banco estiver vazio, confira os contadores e use primeiro
   `deploy/reset-supabase-flask-schema.sql`; ele aborta se detectar qualquer dado ou
   indício de migrações Flask já iniciadas. O script remove as quatro políticas
   `factorpro_storage_*` que dependem das funções antigas, mas preserva o bucket e os
   arquivos do Storage. Só depois execute o script de migração.
   O script muda para `backend/` antes de invocar
   Flask-Migrate. Isso faz o comando encontrar `backend/migrations` e usa a
   configuração local de desenvolvimento, sem exigir SMTP para migrar:

   ```powershell
   powershell -ExecutionPolicy Bypass -File .\deploy\migrate-supabase.ps1
   ```

   O script imprime a revisão atual ao concluir. Deve ser a revisão mais recente do
   código (`8b4e1d7c2a90` nesta versão). Só então
   execute `deploy/supabase-admin.sql` no SQL
   Editor. O erro `relation public.users does not exist` significa que essa etapa
   de migração ainda não foi aplicada; não crie apenas `users` manualmente, pois o
   restante das tabelas também é necessário para a aplicação.

   O projeto Supabase atualmente indicado é `mhcwqeymizxkcbrwslyx`; o Session Pooler
   confirmado pelo usuário é `aws-0-sa-east-1.pooler.supabase.com:5432`, usuário
   `postgres.mhcwqeymizxkcbrwslyx`. O script usa esses dados, valida o project ref e
   solicita a senha em entrada oculta. Confirme que a Vercel e a migração apontam para
   o mesmo projeto.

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

PostgreSQL e SMTP precisam ser provedores externos. Na Vercel, `/tmp` e efemero e nao e
compartilhado entre execucoes. O Cron diario envia o ZIP ao e-mail configurado nas
preferencias de backup; isso exige `CRON_SECRET`, SMTP e destinatario preenchido. O pacote
contem JSON e XLSX com todas as tabelas e pode incluir fotos que estejam acessiveis no
diretorio local daquela execucao. Para garantir a persistencia das fotos e logotipos entre
execucoes, configure tambem armazenamento de objetos. A importacao e o download direto
pela Function aceitam arquivos de ate 4 MB por causa do limite de payload da Vercel;
arquivos maiores precisam de um fluxo com armazenamento de objetos.

O formato `services` e beta na Vercel. Se o preset **Services** nao estiver disponivel
na conta, este arquivo nao sera compilado como dois servicos; habilite esse preset ou
publique frontend e backend como projetos separados.
