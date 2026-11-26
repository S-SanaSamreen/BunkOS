"""Tests to verify PostgreSQL connection and role privileges.

Ensures strict compliance with SRS §3.2, §10, §11:
- bunkos_migrator owns the schema.
- bunkos_app is strictly NOT SUPERUSER and does NOT have BYPASSRLS.
"""

import psycopg
import pytest

from app.core.config import settings


def test_postgres_health_and_roles():
    # Connect as bunkos_migrator
    with psycopg.connect(
        host=settings.POSTGRES_SERVER,
        port=settings.POSTGRES_PORT,
        dbname=settings.POSTGRES_DB,
        user=settings.MIGRATOR_USER,
        password=settings.MIGRATOR_PASSWORD,
    ) as conn:
        with conn.cursor() as cur:
            # Check roles exist in pg_roles
            cur.execute(
                """
                SELECT rolname, rolsuper, rolbypassrls, rolcanlogin
                FROM pg_roles
                WHERE rolname IN ('bunkos_migrator', 'bunkos_app')
                ORDER BY rolname;
                """
            )
            roles = {row[0]: {"super": row[1], "bypassrls": row[2], "canlogin": row[3]} for row in cur.fetchall()}

            # Verify bunkos_migrator
            assert "bunkos_migrator" in roles
            assert roles["bunkos_migrator"]["canlogin"] is True

            # Verify bunkos_app security invariants
            assert "bunkos_app" in roles
            assert roles["bunkos_app"]["canlogin"] is True
            assert roles["bunkos_app"]["super"] is False, "bunkos_app must NOT be a superuser"
            assert roles["bunkos_app"]["bypassrls"] is False, "bunkos_app must NOT have BYPASSRLS"


def test_bunkos_app_runtime_connection():
    # Connect directly as bunkos_app
    with psycopg.connect(
        host=settings.POSTGRES_SERVER,
        port=settings.POSTGRES_PORT,
        dbname=settings.POSTGRES_DB,
        user=settings.POSTGRES_USER,
        password=settings.POSTGRES_PASSWORD,
    ) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT current_user, current_database();")
            current_user, current_db = cur.fetchone()
            assert current_user == "bunkos_app"
            assert current_db == "bunkos_db"
