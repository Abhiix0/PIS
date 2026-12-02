import psycopg

url = "postgresql://nexgauge:nexgauge@127.0.0.1:5434/nexgauge_dev"
conn = psycopg.connect(url)
funcs = conn.execute("SELECT proname FROM pg_proc WHERE proname LIKE 'nexgauge_%'").fetchall()
print("functions:", [r[0] for r in funcs])
trigs = conn.execute(
    "SELECT trigger_name FROM information_schema.triggers WHERE event_object_table='audit_events'"
).fetchall()
print("triggers:", [r[0] for r in trigs])
vers = conn.execute("SELECT version_num FROM alembic_version").fetchall()
print("alembic:", vers)
conn.close()
