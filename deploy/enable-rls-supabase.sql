-- FACTOR PRO - ativa Row Level Security nas tabelas da aplicação (Supabase)
-- Objetivo: bloquear acesso via Supabase Data API (roles anon/authenticated)
-- quando RLS estiver habilitado, sem quebrar o backend Flask que usa conexão
-- PostgreSQL direta (role postgres / connection string do pooler).
--
-- SEGURO para este app: NÃO usa FORCE ROW LEVEL SECURITY.
-- O role postgres (dono/privilegiado usado pelo backend) continua com acesso.
-- Roles anon/authenticated do Supabase ficam sem políticas e, portanto, sem acesso.
--
-- Execute no Supabase SQL Editor do projeto correto (mhcwqeymizxkcbrwslyx).
-- Não execute scripts de reset/schema neste banco.

BEGIN;

ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.clients ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.cheques ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.boletos ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.cash_entries ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.operations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.receipts ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.document_attachments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.loans ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.installments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.password_reset_tokens ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.email_verification_tokens ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.report_filters ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.agenda_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.quick_entries ENABLE ROW LEVEL SECURITY;

-- Não alterar alembic_version: tabela interna do Alembic.

COMMIT;

-- Conferência (rode após o COMMIT):
-- SELECT schemaname, tablename, rowsecurity
-- FROM pg_tables
-- WHERE schemaname = 'public'
-- ORDER BY tablename;
