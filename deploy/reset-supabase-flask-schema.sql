-- Recuperacao do projeto mhcwqeymizxkcbrwslyx antes da primeira migracao Flask.
-- Execute somente no projeto correto e depois de conferir que todos os contadores
-- das tabelas estao zerados. O bloco de seguranca aborta se encontrar qualquer linha,
-- usuarios Supabase Auth, public.users ou uma tabela alembic_version.
-- Remove somente objetos criados por supabase_schema.sql; nao remove auth.users,
-- arquivos/buckets do Storage, extensoes ou schemas do sistema Supabase.

BEGIN;

DO $$
DECLARE
    table_name text;
    has_rows boolean;
    target_tables text[] := ARRAY[
        'profiles',
        'audit_logs',
        'clients',
        'operations',
        'cheques',
        'boletos',
        'receipts',
        'loans',
        'installments',
        'document_attachments',
        'agenda_events',
        'report_filters',
        'settings'
    ];
BEGIN
    IF to_regclass('public.users') IS NOT NULL THEN
        RAISE EXCEPTION 'Abortado: public.users já existe; não é o estado inicial esperado.';
    END IF;

    IF to_regclass('public.alembic_version') IS NOT NULL THEN
        RAISE EXCEPTION 'Abortado: public.alembic_version já existe; confira as migrações antes de limpar.';
    END IF;

    IF to_regclass('auth.users') IS NOT NULL THEN
        EXECUTE 'SELECT EXISTS (SELECT 1 FROM auth.users LIMIT 1)' INTO has_rows;
        IF has_rows THEN
            RAISE EXCEPTION 'Abortado: auth.users contém usuários; preserve os dados antes de continuar.';
        END IF;
    END IF;

    FOREACH table_name IN ARRAY target_tables LOOP
        IF to_regclass(format('public.%I', table_name)) IS NOT NULL THEN
            EXECUTE format('SELECT EXISTS (SELECT 1 FROM public.%I LIMIT 1)', table_name)
                INTO has_rows;
            IF has_rows THEN
                RAISE EXCEPTION 'Abortado: public.% contém registros; nenhum objeto foi removido.', table_name;
            END IF;
        END IF;
    END LOOP;
END;
$$;

-- O trigger foi instalado em auth.users pelo schema alternativo; remova apenas esse trigger.
DROP TRIGGER IF EXISTS factorpro_auth_user_created ON auth.users;

DROP TABLE IF EXISTS
    public.report_filters,
    public.document_attachments,
    public.installments,
    public.agenda_events,
    public.receipts,
    public.cheques,
    public.boletos,
    public.loans,
    public.operations,
    public.clients,
    public.settings,
    public.audit_logs,
    public.profiles;

-- Essas politicas no schema Storage referenciam as funcoes abaixo. Remova somente
-- as politicas FACTOR PRO; o bucket e quaisquer arquivos permanecem intactos.
DROP POLICY IF EXISTS factorpro_storage_read ON storage.objects;
DROP POLICY IF EXISTS factorpro_storage_upload ON storage.objects;
DROP POLICY IF EXISTS factorpro_storage_update ON storage.objects;
DROP POLICY IF EXISTS factorpro_storage_remove ON storage.objects;

DROP FUNCTION IF EXISTS public.factorpro_is_active();
DROP FUNCTION IF EXISTS public.factorpro_has_role(text[]);
DROP FUNCTION IF EXISTS public.factorpro_role();
DROP FUNCTION IF EXISTS public.factorpro_create_profile();
DROP FUNCTION IF EXISTS public.factorpro_set_updated_at();
DROP FUNCTION IF EXISTS public.factorpro_audit_row_change();
DROP FUNCTION IF EXISTS public.factorpro_limit_report_filters();
DROP FUNCTION IF EXISTS public.factorpro_set_updated_by();

COMMIT;
