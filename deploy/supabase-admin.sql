-- Administrador inicial FACTOR PRO para o SQL Editor do Supabase.
-- Pré-requisito: executar as migrações Flask/Alembic antes deste script.
-- Credenciais de primeiro acesso:
--   e-mail: claudionorpeixinhoweb@gmail.com
--   senha:  @csp1974
-- A troca de senha é obrigatória no primeiro login.
-- Reexecutar este script redefine a senha acima.

BEGIN;

INSERT INTO public.users (
    name,
    email,
    password_hash,
    role,
    is_active,
    must_change_password,
    last_login_at,
    created_at,
    updated_at,
    created_by_id,
    updated_by_id
)
VALUES (
    'Administrador Master',
    'claudionorpeixinhoweb@gmail.com',
    'pbkdf2:sha256:600000$joeq0ATymsKKf0Kz$251b730663df6a577b471e3ea7213faf93602955cc29f02a7b5efbb66d184c5c',
    'ADMIN',
    TRUE,
    TRUE,
    NULL,
    CURRENT_TIMESTAMP,
    CURRENT_TIMESTAMP,
    NULL,
    NULL
)
ON CONFLICT (email) DO UPDATE SET
    name = EXCLUDED.name,
    password_hash = EXCLUDED.password_hash,
    role = 'ADMIN',
    is_active = TRUE,
    must_change_password = TRUE,
    updated_at = CURRENT_TIMESTAMP;

COMMIT;
