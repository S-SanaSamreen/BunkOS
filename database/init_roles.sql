-- BunkOS Database Roles Initialization
-- Strictly separates DDL migration owner from runtime application role.

-- 1. Create bunkos_migrator (Schema & table owner, executes Alembic migrations)
DO
$$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'bunkos_migrator') THEN
        CREATE ROLE bunkos_migrator WITH LOGIN PASSWORD 'migrator_dev_secret' CREATEDB;
    END IF;
END
$$;

-- 2. Create bunkos_app (Runtime application user used by FastAPI)
-- Strictly enforce: NOSUPERUSER, NOBYPASSRLS, NOCREATEDB, NOCREATEROLE
DO
$$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'bunkos_app') THEN
        CREATE ROLE bunkos_app WITH
            LOGIN
            PASSWORD 'app_dev_secret'
            NOSUPERUSER
            NOBYPASSRLS
            NOCREATEDB
            NOCREATEROLE
            NOREPLICATION;
    ELSE
        ALTER ROLE bunkos_app WITH
            NOSUPERUSER
            NOBYPASSRLS
            NOCREATEDB
            NOCREATEROLE
            NOREPLICATION;
    END IF;
END
$$;

-- 3. Set ownership of database to bunkos_migrator
ALTER DATABASE bunkos_db OWNER TO bunkos_migrator;

-- 4. Schema privileges in bunkos_db
GRANT CONNECT ON DATABASE bunkos_db TO bunkos_app;
GRANT USAGE, CREATE ON SCHEMA public TO bunkos_migrator;
GRANT USAGE ON SCHEMA public TO bunkos_app;

-- 5. Default privileges for future tables created by bunkos_migrator
ALTER DEFAULT PRIVILEGES FOR ROLE bunkos_migrator IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO bunkos_app;

ALTER DEFAULT PRIVILEGES FOR ROLE bunkos_migrator IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO bunkos_app;
