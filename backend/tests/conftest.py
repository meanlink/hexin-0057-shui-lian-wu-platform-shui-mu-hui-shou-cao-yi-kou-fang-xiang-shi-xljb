import os

import pytest
import psycopg
from psycopg.rows import dict_row

from core.passwords import encode_password

DSN = "postgresql://hexin@127.0.0.1:17986/hexin"
TEST_ROLE = "hexin_test"


@pytest.fixture(scope="session", autouse=True)
def _test_role():
    # 与应用启动行为一致：先确保全部迁移已应用，测试才能假设表结构存在
    from core.bootstrap import migrate
    migrate()
    owner = psycopg.connect(DSN, autocommit=True)
    # 清掉其他流程（如启动 seed/冒烟脚本）残留的已提交数据，但保留迁移记录
    owner.execute(
        "DO $$ DECLARE r record; BEGIN "
        "FOR r IN SELECT tablename FROM pg_tables WHERE schemaname='public' "
        "AND tablename <> 'schema_migrations' LOOP "
        "EXECUTE format('TRUNCATE TABLE %I RESTART IDENTITY CASCADE', r.tablename); "
        "END LOOP; END $$;"
    )
    owner.execute(f"DROP ROLE IF EXISTS {TEST_ROLE}")
    owner.execute(f"CREATE ROLE {TEST_ROLE} LOGIN PASSWORD 'test'")
    owner.execute(f"GRANT CONNECT ON DATABASE hexin TO {TEST_ROLE}")
    owner.execute("GRANT USAGE ON SCHEMA public TO hexin_test")
    owner.execute(
        "DO $$ DECLARE r record; BEGIN "
        "FOR r IN SELECT tablename FROM pg_tables WHERE schemaname='public' LOOP "
        "EXECUTE format('GRANT SELECT,INSERT,UPDATE,DELETE ON %I TO hexin_test', r.tablename); "
        "END LOOP; END $$;"
    )
    owner.execute(
        "DO $$ DECLARE r record; BEGIN "
        "FOR r IN SELECT sequence_name FROM information_schema.sequences "
        "WHERE sequence_schema='public' LOOP "
        "EXECUTE format('GRANT USAGE,SELECT ON SEQUENCE %I TO hexin_test', r.sequence_name); "
        "END LOOP; END $$;"
    )
    owner.close()
    yield
    owner = psycopg.connect(DSN, autocommit=True)
    owner.execute(f"DROP OWNED BY {TEST_ROLE}")
    owner.execute(f"DROP ROLE IF EXISTS {TEST_ROLE}")
    owner.close()


@pytest.fixture
def conn():
    """One connection per test; everything rolls back at the end."""
    connection = psycopg.connect(DSN, row_factory=dict_row)
    connection.autocommit = False
    yield connection
    connection.rollback()
    connection.close()


@pytest.fixture
def users(conn):
    for name, role in (("admin", "admin"), ("operator", "operator"), ("viewer", "viewer")):
        conn.execute(
            "INSERT INTO users(username,password,role) VALUES (%s,%s,%s) "
            "ON CONFLICT (username) DO NOTHING",
            (name, encode_password(f"{name}-pw"), role),
        )
    return {"admin": "admin", "operator": "operator", "viewer": "viewer"}


@pytest.fixture
def splash09(conn):
    from domain.seed import seed
    seed(conn)
    return "SPLASH-09"


@pytest.fixture
def splash12(conn):
    from domain.seed import seed, LINEAR_TRIAL
    seed(conn)
    return LINEAR_TRIAL
