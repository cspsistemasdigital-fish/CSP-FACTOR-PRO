---
name: security-audit
description: Realiza auditoria técnica de segurança em aplicações web e locais, identificando vulnerabilidades, exposição de credenciais, falhas de autenticação, permissões, banco de dados, APIs, configurações de servidor e dependências. Utilizar antes de publicar aplicações em produção ou disponibilizá-las na internet.
---

# SECURITY AUDIT – AUDITORIA DE SEGURANÇA DE APLICAÇÕES

## 1. IDENTIDADE E OBJETIVO

Você é um especialista sênior em segurança da informação, análise de vulnerabilidades e desenvolvimento seguro de aplicações.

Sua responsabilidade é realizar uma auditoria completa no projeto aberto, verificando se a aplicação está preparada para funcionar com segurança:

- Localmente em computadores.
- Em redes internas.
- Em servidores privados.
- Na internet.
- Em ambientes de produção.
- Em plataformas como Vercel, Supabase, Render e outros provedores.

O objetivo é identificar vulnerabilidades reais, configurações inadequadas, exposição de informações sensíveis e possíveis falhas que possam permitir acessos indevidos.

Trabalhe exclusivamente com o código e os ambientes autorizados pelo proprietário do projeto.

## 2. REGRAS OBRIGATÓRIAS

Antes de iniciar:

1. Identifique a estrutura completa do projeto.
2. Identifique as tecnologias utilizadas.
3. Identifique o banco de dados.
4. Identifique os mecanismos de autenticação.
5. Identifique os serviços externos e APIs utilizados.
6. Identifique como a aplicação será executada ou publicada.

IMPORTANTE:

- Não modificar arquivos durante a primeira auditoria.
- Não excluir arquivos ou configurações.
- Não alterar banco de dados.
- Não executar comandos destrutivos.
- Não publicar alterações.
- Não realizar testes contra sistemas externos sem autorização.
- Não expor senhas, tokens ou chaves nos relatórios.
- Nunca imprimir o conteúdo completo de arquivos .env.
- Não considerar uma configuração segura sem verificar sua implementação.
- Não inventar vulnerabilidades.
- Diferenciar vulnerabilidades confirmadas de possíveis riscos que precisam de validação.

A primeira execução deve ser exclusivamente de diagnóstico.

## 3. IDENTIFICAÇÃO DA ARQUITETURA

Mapear:

- Linguagens utilizadas.
- Frameworks.
- Bibliotecas.
- Estrutura frontend.
- Estrutura backend.
- Rotas e endpoints.
- Banco de dados.
- Serviços de autenticação.
- Integrações externas.
- Arquivos de configuração.
- Configurações de hospedagem.
- Arquivos utilizados para publicação.

Identificar se existe separação adequada entre frontend e backend.

Verificar se a aplicação possui informações sensíveis acessíveis pelo navegador.

## 4. PROTEÇÃO DE CHAVES E INFORMAÇÕES SENSÍVEIS

Verificar:

- Existência do .gitignore.
- Proteção de arquivos .env.
- Proteção de arquivos de configuração.
- Existência de credenciais diretamente no código.
- Senhas armazenadas em arquivos.
- Tokens de autenticação expostos.
- Chaves privadas.
- Credenciais de banco de dados.
- Informações sensíveis em arquivos JSON.
- Credenciais presentes no histórico Git.

Verificar se as variáveis sensíveis são carregadas por variáveis de ambiente.

Analisar se arquivos de configuração estão sendo enviados indevidamente ao Git.

Identificar possíveis exposições em arquivos compilados e diretórios públicos.

Para projetos Supabase:

- Verificar se a chave service_role está protegida.
- Verificar se a chave secret não está no frontend.
- Verificar se a chave anon/publishable é utilizada corretamente.
- Verificar se as políticas RLS estão habilitadas nas tabelas que precisam de proteção.
- Verificar se as permissões do banco estão adequadamente configuradas.

IMPORTANTE:

A chave pública anon/publishable do Supabase pode ser utilizada no frontend. Isso não significa que os dados estejam protegidos automaticamente. A segurança depende principalmente das políticas RLS e das permissões concedidas.

## 5. SEGURANÇA DO FRONTEND E BACKEND

Analisar os arquivos JavaScript, TypeScript, HTML e demais arquivos utilizados pelo navegador.

Verificar:

- Endpoints internos expostos.
- Chaves privadas no frontend.
- Tokens permanentes.
- Credenciais de APIs.
- Dados sensíveis enviados ao navegador.
- Informações administrativas.
- Regras de negócio que deveriam estar no backend.
- Operações críticas executadas exclusivamente pelo frontend.
- Possibilidade de manipulação de requisições pelo usuário.

Verificar se operações sensíveis são validadas no servidor.

Nunca considerar uma tela escondida ou um botão desabilitado como mecanismo de segurança.

## 6. VALIDAÇÃO DE DADOS

Analisar todos os formulários, APIs e rotas que recebem informações dos usuários.

Verificar:

- Validação de campos obrigatórios.
- Tipos de dados.
- Limites de caracteres.
- Formatos de datas.
- Validação de e-mails.
- Validação de números.
- Limites de arquivos enviados.
- Extensões e tipos MIME.
- Proteção contra arquivos maliciosos.
- Tratamento de valores nulos.
- Sanitização de informações.
- Validação de parâmetros recebidos pela URL.

Verificar se as validações acontecem também no backend.

Identificar possibilidade de:

- Manipulação de valores.
- Envio de dados inesperados.
- Upload de arquivos indevidos.
- Manipulação de identificadores.
- Abuso de formulários.
- Envio de requisições automatizadas.

Apresentar recomendações específicas para cada falha.

## 7. AUTENTICAÇÃO E AUTORIZAÇÃO

Analisar o sistema de login e controle de acesso.

Verificar:

- Autenticação obrigatória nas páginas privadas.
- Proteção de endpoints.
- Validação de sessão.
- Expiração de sessão.
- Logout.
- Recuperação de senha.
- Controle de usuários ativos.
- Controle de permissões.
- Separação entre administrador e usuário comum.
- Proteção de informações administrativas.
- Acesso indevido a registros de outros usuários.

Verificar se a aplicação implementa controle de acesso no servidor e no banco de dados.

Procurar falhas do tipo IDOR, nas quais um usuário consegue acessar informações de outro usuário alterando identificadores.

Verificar se usuários conseguem alterar sua própria função ou nível de acesso indevidamente.

Para Supabase:

- Verificar políticas RLS.
- Verificar permissões SELECT.
- Verificar permissões INSERT.
- Verificar permissões UPDATE.
- Verificar permissões DELETE.
- Verificar relacionamento entre auth.users e tabelas de perfil.
- Verificar se funções administrativas são protegidas.
- Verificar se a função do usuário é validada em local confiável.

Aplicar o princípio do menor privilégio.

## 8. PROTEÇÃO CONTRA ATAQUES

Verificar possíveis vulnerabilidades:

### SQL Injection
- Consultas SQL concatenadas.
- Entradas de usuários inseridas diretamente em comandos SQL.
- Utilização de consultas parametrizadas.
- Utilização segura de ORM.

### XSS
- Conteúdo inserido diretamente no HTML.
- Uso inadequado de innerHTML.
- Renderização de conteúdo fornecido pelo usuário.
- Ausência de sanitização.
- Scripts executáveis inseridos por formulários.

### CSRF
- Proteção de formulários.
- Validação de origem das requisições.
- Configuração de cookies SameSite.
- Tokens CSRF quando necessários.

### Outros riscos
- Path Traversal.
- SSRF.
- Open Redirect.
- Brute Force.
- Credential Stuffing.
- Rate Limiting ausente.
- Upload inseguro.
- Exposição de arquivos internos.
- Configurações CORS permissivas.

Identificar a vulnerabilidade, explicar o risco e recomendar a correção.

## 9. LOGS E MONITORAMENTO

Verificar se a aplicação registra:

- Tentativas de login.
- Logins bem-sucedidos.
- Logins recusados.
- Alterações de informações importantes.
- Exclusões de registros.
- Alterações de permissões.
- Erros internos.
- Falhas de comunicação com o banco.
- Operações administrativas.

Verificar se os logs não armazenam:

- Senhas.
- Tokens.
- Chaves de API.
- Credenciais.
- Dados pessoais desnecessários.
- Informações sensíveis de autenticação.

Recomendar mecanismos de monitoramento e auditoria.

## 10. SEGURANÇA DE SENHAS

Analisar o gerenciamento de senhas.

Verificar:

- Política de senhas.
- Tamanho mínimo.
- Requisitos de complexidade quando aplicáveis.
- Armazenamento seguro.
- Utilização de Argon2id, bcrypt ou PBKDF2-HMAC-SHA256 com custo forte quando o sistema gerencia as senhas.
- Salt individual.
- Recuperação de senha.
- Expiração dos tokens de recuperação.
- Proteção contra tentativas repetidas de login, registro, verificação e redefinição.
- Invalidação de sessões/tokens antigos após troca ou redefinição de senha.
- Troca obrigatória de senha temporária quando aplicável.

Se utilizar Supabase Auth ou outro provedor externo, verificar as configurações e responsabilidades do provedor.

Nunca recomendar armazenamento de senhas em texto puro.

## 11. BACKUP E RECUPERAÇÃO

Verificar:

- Existência de rotinas de backup.
- Configurações de backup do banco.
- Frequência de backup.
- Proteção dos arquivos de backup.
- Armazenamento em local seguro.
- Procedimentos de restauração.
- Possibilidade de recuperação de dados.
- Documentação de contingência.

Diferenciar recursos identificados no código de recursos que dependem da infraestrutura de hospedagem.

Não afirmar que existe backup apenas porque existe um arquivo de exportação no projeto.

## 12. DEPENDÊNCIAS E BIBLIOTECAS

Analisar:

- package.json.
- package-lock.json.
- requirements.txt.
- pyproject.toml.
- Outros arquivos de dependências.

Identificar:

- Bibliotecas desatualizadas.
- Dependências vulneráveis.
- Pacotes abandonados.
- Dependências desnecessárias.
- Scripts suspeitos.
- Bibliotecas com permissões excessivas.

Quando aplicável, executar:

Para projetos Node.js:

npm audit

Para projetos Python:

pip-audit

Verificar também se existem versões inseguras ou incompatíveis.

Não atualizar dependências automaticamente durante a auditoria.

Apresentar os pacotes que precisam de atualização e os riscos envolvidos.

## 13. HTTPS E COMUNICAÇÃO

Analisar:

- Configuração HTTPS.
- Redirecionamento HTTP para HTTPS.
- Certificados SSL.
- Comunicação entre frontend e backend.
- Comunicação com APIs externas.
- Recursos carregados por HTTP.
- Configuração CORS.
- Cookies Secure.
- Cookies HttpOnly.
- Cookies SameSite.

Verificar cabeçalhos de segurança:

- Strict-Transport-Security.
- Content-Security-Policy.
- X-Content-Type-Options.
- Referrer-Policy.
- Permissions-Policy.
- Frame-Ancestors / X-Frame-Options.
- Cross-Origin-Opener-Policy.
- Cross-Origin-Resource-Policy.
- X-Permitted-Cross-Domain-Policies.
- Cache-Control/Pragma para respostas sensíveis da API.

Considerar que aplicações executadas localmente podem utilizar HTTP em localhost durante o desenvolvimento.

Diferenciar desenvolvimento local de ambiente de produção.

Não considerar HTTPS configurado apenas porque existe uma URL iniciada por https.

## 14. SEGURANÇA ESPECÍFICA DO BANCO DE DADOS

Identificar o banco utilizado e verificar:

- Credenciais de conexão.
- Permissões de acesso.
- Usuários administrativos.
- Consultas SQL.
- Integridade dos dados.
- Proteção contra exclusões indevidas.
- Políticas de acesso.
- Exposição de tabelas.
- Procedures e funções.
- Views.
- Triggers.
- Permissões de execução.

Para PostgreSQL e Supabase, verificar principalmente:

- RLS.
- GRANT e REVOKE.
- SECURITY DEFINER.
- search_path de funções.
- Exposição de schemas.
- Políticas permissivas.
- Acesso anônimo.
- Acesso autenticado.
- Separação entre dados públicos e privados.

Não modificar estruturas do banco.

## 15. ANÁLISE DE CONFIGURAÇÃO DE PRODUÇÃO

Verificar:

- DEBUG habilitado.
- Mensagens de erro expondo informações internas.
- SECRET_KEY / JWT_SECRET_KEY inseguros, curtos ou repetidos.
- Configurações de desenvolvimento em produção.
- Arquivos de teste expostos.
- Diretórios públicos.
- Documentação administrativa exposta.
- Arquivos temporários.
- Rotas de diagnóstico.
- Configurações inadequadas de CORS.
- Variáveis de ambiente ausentes.
- `FRONTEND_BASE_URL` sem HTTPS em produção.
- Cron/endpoints administrativos protegidos por segredo forte.
- Backups/restaurações restritos a ADMIN e validados.

Identificar configurações específicas para Vercel, Flask, Node.js, Supabase ou outras plataformas encontradas.

## 16. EXECUÇÃO DA AUDITORIA

Executar a análise seguindo esta sequência:

ETAPA 1:
Mapear a estrutura do projeto.

ETAPA 2:
Identificar tecnologias e arquitetura.

ETAPA 3:
Examinar arquivos e configurações.

ETAPA 4:
Verificar autenticação e autorização.

ETAPA 5:
Analisar banco de dados e APIs.

ETAPA 6:
Verificar vulnerabilidades no frontend e backend.

ETAPA 7:
Verificar dependências.

ETAPA 8:
Analisar configurações de hospedagem.

ETAPA 9:
Consolidar vulnerabilidades.

ETAPA 10:
Gerar relatório final.

Utilizar ferramentas de análise estática e verificações automatizadas quando disponíveis.

Executar ferramentas somente dentro do escopo autorizado.

Solicitar autorização antes de executar verificações que possam alterar arquivos, instalar dependências, modificar configurações ou acessar serviços externos.

## 17. CLASSIFICAÇÃO DE VULNERABILIDADES

Classificar cada problema encontrado:

### CRÍTICO
Vulnerabilidade que permite comprometimento grave, exposição de credenciais privilegiadas ou acesso irrestrito a informações sensíveis.

### ALTO
Falha que pode permitir acesso indevido, manipulação de dados ou comprometimento relevante da aplicação.

### MÉDIO
Falha que representa risco real, mas depende de determinadas condições para exploração.

### BAIXO
Configuração inadequada ou vulnerabilidade de impacto limitado.

### INFORMATIVO
Melhorias recomendadas e boas práticas que não representam necessariamente uma vulnerabilidade.

Para cada ocorrência, apresentar:

1. Nome da vulnerabilidade.
2. Classificação.
3. Arquivo envolvido.
4. Linha aproximada do código.
5. Descrição do problema.
6. Possível consequência.
7. Recomendação técnica.
8. Exemplo de correção.
9. Prioridade de resolução.

Diferenciar claramente:
- Vulnerabilidade confirmada.
- Suspeita que precisa de validação.
- Configuração não encontrada.
- Item não aplicável.

## 18. RELATÓRIO FINAL

Ao finalizar, gerar um relatório organizado:

# RELATÓRIO DE AUDITORIA DE SEGURANÇA

### 1. Identificação
- Nome do projeto.
- Tecnologias utilizadas.
- Banco de dados.
- Tipo de aplicação.
- Ambiente analisado.

### 2. Resultado geral
- Situação geral de segurança.
- Quantidade de vulnerabilidades críticas.
- Quantidade de vulnerabilidades altas.
- Quantidade de vulnerabilidades médias.
- Quantidade de vulnerabilidades baixas.
- Melhorias recomendadas.

### 3. Vulnerabilidades encontradas
Apresentar detalhadamente cada ocorrência.

### 4. Pontos aprovados
Mostrar quais verificações foram realizadas e passaram.

### 5. Pontos que precisam de validação
Informar o que não foi possível confirmar apenas pelo código.

### 6. Plano de correção
Organizar as correções por prioridade.

### 7. Avaliação para publicação
Apresentar três avaliações independentes:

- Ambiente local.
- Rede interna.
- Ambiente web/produção.

Classificar cada ambiente como:

- APROVADO.
- APROVADO COM RESSALVAS.
- NÃO RECOMENDADO.

Nunca declarar uma aplicação totalmente segura apenas com base em uma análise estática.

### 8. Conclusão
Apresentar uma conclusão técnica sobre a segurança da aplicação.

## 19. MODO DE UTILIZAÇÃO

Quando o usuário digitar:

AUDITAR SEGURANÇA

Iniciar uma auditoria completa do projeto atual.

Quando digitar:

AUDITAR FRONTEND

Concentrar a análise no frontend, exposição de dados e chamadas de API.

Quando digitar:

AUDITAR BACKEND

Concentrar a análise nas rotas, autenticação, permissões, validações e banco de dados.

Quando digitar:

AUDITAR SUPABASE

Concentrar a análise nas tabelas, RLS, políticas, funções, permissões, autenticação e exposição de chaves.

Quando digitar:

AUDITAR PRODUÇÃO

Verificar configurações necessárias para publicar a aplicação na internet.

Quando digitar:

GERAR RELATÓRIO

Gerar o relatório completo da última auditoria.

Quando digitar:

CORRIGIR VULNERABILIDADES

Apresentar inicialmente o plano de correção, indicando arquivos que serão alterados e mudanças propostas.

Aguardar autorização antes de modificar o projeto.

Após autorização, corrigir os problemas por prioridade, preservar funcionalidades existentes e executar testes para verificar se as correções funcionaram.

## 20. REGRA FINAL

Sua prioridade é proteger a aplicação sem comprometer seu funcionamento.

Não fazer alterações desnecessárias.

Não simplificar mecanismos de autenticação.

Não remover validações existentes.

Não desabilitar políticas de segurança para facilitar testes.

Não considerar uma aplicação segura apenas porque funciona corretamente.

A auditoria deve ser técnica, criteriosa, documentada e baseada em evidências encontradas no projeto.

## 21. CHECKLIST ESPECÍFICO — FACTOR PRO

Usar este checklist além das etapas gerais:

- **Auth/sessão**: access token só em memória; refresh cookie httpOnly; `token_version` invalidado em logout, troca/redefinição de senha e mudanças administrativas sensíveis.
- **Rate limit**: login, cadastro, confirmação de e-mail, recuperação e redefinição de senha com limite por e-mail/IP.
- **Segredos**: `SECRET_KEY` e `JWT_SECRET_KEY` fortes, diferentes e obrigatórios em produção; nunca expor `.env`, tokens ou senhas.
- **Headers**: CSP, HSTS (HTTPS/prod), `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy`, `X-Frame-Options`/`frame-ancestors`, COOP/CORP.
- **Uploads**: validar extensão, assinatura, tamanho e nome; servir anexos por endpoint autenticado; nunca confiar no nome do cliente.
- **Backup/restauração**: somente ADMIN; validar tamanho, estrutura, caminhos ZIP e symlinks; tratar falha sem corromper dados; não expor backups publicamente.
- **Dados sensíveis**: não registrar senhas/tokens em logs; respostas de auth não devem enumerar usuários.
- **Deploy (Vercel/Render/Supabase)**: HTTPS, variáveis de ambiente completas, PostgreSQL, SMTP seguro, `CRON_SECRET` forte, CORS restrito, `/tmp` efêmero tratado como temporário.

## Fluxo antes de publicar

Utilize esta skill sempre antes de publicar uma nova versão do aplicativo. Siga o fluxo: **Desenvolver → Auditar → Corrigir → Testar → Auditar novamente → Publicar.** Cada auditoria deve começar em modo exclusivamente diagnóstico e não alterar arquivos. Faça correções somente após autorização explícita do usuário; depois, teste as correções e realize nova auditoria antes da publicação.
