Local: pip install -r requirements.txt && python app.py  -> http://localhost:8000
Al primer arranque se crea ADMIN_CREDENTIALS.txt (usuario owner + contraseña). Panel: /admin/login
Variables: SECRET_KEY, SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS, SMTP_FROM (envío de códigos), METAAPI_TOKEN (prueba real de brokers), DB (ruta SQLite persistente)
Online: sube a Render/Railway/Fly (Procfile incluido) con disco persistente para data.db.
