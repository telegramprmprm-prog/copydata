
import os,sqlite3,random,smtplib,secrets,json,time
from email.message import EmailMessage
from datetime import datetime,timedelta
from flask import Flask,request,session,redirect,g,render_template_string,jsonify
from werkzeug.security import generate_password_hash as H, check_password_hash as C
app=Flask(__name__); app.secret_key=os.environ.get("SECRET_KEY","change-me-"+secrets.token_hex(8))
DB=os.environ.get("DB","data.db"); TRIAL_DAYS=2
def db():
    if "db" not in g: g.db=sqlite3.connect(DB); g.db.row_factory=sqlite3.Row
    return g.db
@app.teardown_appcontext
def cl(e):
    d=g.pop("db",None); d and d.close()
def q(s,a=(),one=False,commit=False):
    c=db().execute(s,a)
    if commit: db().commit()
    r=c.fetchall(); return (r[0] if r else None) if one else r
def init():
    d=sqlite3.connect(DB); d.executescript("""
    create table if not exists users(id integer primary key,email text unique,pw text,verified int default 0,code text,code_exp real,trial_end text,created text);
    create table if not exists admin(id integer primary key,user text,pw text);
    create table if not exists settings(k text primary key,v text);
    create table if not exists blocks(id integer primary key,pos int,kind text,title text,body text,btn text,link text,visible int default 1);
    create table if not exists pay(id integer primary key,kind text,label text,detail text,link text,active int default 1);
    create table if not exists plans(id integer primary key,name text,price text,period text,features text,active int default 1);
    create table if not exists faq(id integer primary key,kw text,answer text);
    create table if not exists brokers(id integer primary key,uid int,role text,kind text,broker text,login text,server text,status text,created text);
    create table if not exists copy(id integer primary key,uid int,master int,slave int,mode text,value real,mult real,sl real,tp real,reverse int,active int);
    """)
    if not d.execute("select 1 from admin").fetchone():
        pw=secrets.token_urlsafe(9); d.execute("insert into admin(user,pw) values(?,?)",("owner",H(pw)))
        open("ADMIN_CREDENTIALS.txt","w").write(f"URL: /admin\nUsuario: owner\nContraseña: {pw}\n(Cámbiala dentro del panel y borra este archivo)\n")
        for k,v in dict(site_name="CopyPro",support_email="soporte@tudominio.com",support_whatsapp="",support_info="Atención 24/7 por correo.",trial_days="2",accent="#0a84ff").items(): d.execute("insert into settings values(?,?)",(k,v))
        d.executemany("insert into blocks(pos,kind,title,body,btn,link) values(?,?,?,?,?,?)",[(1,"hero","Copia a los mejores traders","Conecta tu broker, configura lotaje y deja que el copiado trabaje en VPS 24/7.","Prueba gratis 2 días","/register"),(2,"feature","Cualquier broker","MT4/MT5 reales y demo con prueba de conexión.","",""),(3,"feature","VPS incluido","Ejecución estable 24/7.","",""),(4,"feature","Control total","Lotaje fijo, multiplicador, % de riesgo, SL/TP.","","")])
        d.executemany("insert into plans(name,price,period,features) values(?,?,?,?)",[("Mensual","29 USD","mes","VPS incluido\nCuentas ilimitadas"),("Anual","249 USD","año","Todo lo del mensual\nAhorra 28%")])
        d.executemany("insert into faq(kw,answer) values(?,?)",[("broker,conectar,servidor","Ve a Cuentas > Agregar. Pulsa 'Probar conexión' antes de guardar: valida número de cuenta, contraseña y servidor."),("prueba,gratis,trial","La prueba dura 2 días desde que verificas tu correo."),("contraseña,olvid","En el login pulsa '¿Olvidaste tu contraseña?' y recibirás un código por correo."),("pago,suscrip,precio","Los métodos de pago y planes están en la sección Suscripción.")])
    d.commit(); d.close()
def S():
    return {r["k"]:r["v"] for r in q("select * from settings")}
def mail(to,subj,body):
    h=os.environ.get("SMTP_HOST")
    if not h: print(f"[EMAIL a {to}] {subj}: {body}",flush=True); return
    m=EmailMessage(); m["From"]=os.environ.get("SMTP_FROM",os.environ["SMTP_USER"]); m["To"]=to; m["Subject"]=subj; m.set_content(body)
    with smtplib.SMTP(h,int(os.environ.get("SMTP_PORT",587))) as s:
        s.starttls(); s.login(os.environ["SMTP_USER"],os.environ["SMTP_PASS"]); s.send_message(m)
def sendcode(email):
    c=f"{random.randint(0,999999):06d}"
    q("update users set code=?,code_exp=? where email=?",(c,time.time()+900,email),commit=True)
    mail(email,"Tu código de verificación",f"Tu código es {c}. Vence en 15 minutos.")
BASE="""<!doctype html><html lang=es><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{{s.site_name}}</title><style>
:root{--a:{{s.accent}};--bg:#f2f2f7;--c:#fff;--t:#000;--m:#8e8e93;--l:#c6c6c8}
@media(prefers-color-scheme:dark){:root{--bg:#000;--c:#1c1c1e;--t:#fff;--l:#38383a}}
*{box-sizing:border-box}body{margin:0;font:16px -apple-system,BlinkMacSystemFont,"SF Pro Text",Inter,sans-serif;background:var(--bg);color:var(--t)}
nav{position:sticky;top:0;backdrop-filter:blur(20px);background:color-mix(in srgb,var(--bg) 80%,transparent);padding:12px 20px;display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid var(--l);z-index:5}
nav a{color:var(--a);text-decoration:none;margin-left:14px;font-weight:500}.w{max-width:960px;margin:auto;padding:20px}
.card{background:var(--c);border-radius:16px;padding:18px;margin:14px 0}.hero{text-align:center;padding:60px 10px}.hero h1{font-size:2.4rem;margin:0 0 10px}
input,select,textarea{width:100%;padding:13px;border:1px solid var(--l);border-radius:12px;background:var(--c);color:var(--t);font:inherit;margin:6px 0}
.b,button{background:var(--a);color:#fff;border:0;border-radius:12px;padding:12px 20px;font:600 16px inherit;text-decoration:none;display:inline-block;cursor:pointer;margin:4px 2px}
.b.g{background:var(--l);color:var(--t)}.b.r{background:#ff3b30}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px}
.m{color:var(--m)}.ok{color:#34c759}.er{color:#ff3b30}small{color:var(--m)}table{width:100%;border-collapse:collapse}td,th{padding:8px;border-bottom:1px solid var(--l);text-align:left}
#chat{position:fixed;right:16px;bottom:calc(16px + env(safe-area-inset-bottom));z-index:9}#cb{display:none;width:min(340px,90vw);background:var(--c);border-radius:16px;padding:12px;box-shadow:0 8px 30px #0004}#cm{height:220px;overflow:auto}
</style></head><body><nav><b>{{s.site_name}}</b><span>
{% if session.uid %}<a href=/dashboard>Panel</a><a href=/logout>Salir</a>{% elif session.admin %}<a href=/admin>Admin</a><a href=/logout>Salir</a>{% else %}<a href=/>Inicio</a><a href=/login>Entrar</a><a href=/register>Crear cuenta</a>{% endif %}</span></nav>
<div class=w>{% if msg %}<div class=card>{{msg}}</div>{% endif %}{{body|safe}}</div>
<div id=chat><button onclick="cb.style.display=cb.style.display=='block'?'none':'block'">💬 Soporte</button><div id=cb><div id=cm></div><input id=ci placeholder="Escribe tu duda..." onkeydown="if(event.key=='Enter')sd()"></div></div>
<script>async function sd(){let t=ci.value;if(!t)return;cm.innerHTML+='<p><b>Tú:</b> '+t.replace(/</g,'&lt;')+'</p>';ci.value='';let r=await fetch('/api/support',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({q:t})});cm.innerHTML+='<p><b>Asistente:</b> '+(await r.json()).a+'</p>';cm.scrollTop=1e9}</script></body></html>"""
def page(body,msg=None):
    return render_template_string(BASE,body=render_template_string(body,s=S(),session=session,q=q,request=request) if "{{" in body or "{%" in body else body,s=S(),msg=msg)
def need(f):
    from functools import wraps
    @wraps(f)
    def w(*a,**k):
        if not session.get("uid"): return redirect("/login")
        u=q("select * from users where id=?",(session["uid"],),one=True)
        if not u or not u["verified"]: return redirect("/login")
        return f(u,*a,**k)
    return w
def adm(f):
    from functools import wraps
    @wraps(f)
    def w(*a,**k):
        if not session.get("admin"): return redirect("/admin/login")
        return f(*a,**k)
    return w
@app.route("/")
def home():
    bl=q("select * from blocks where visible=1 order by pos"); pl=q("select * from plans where active=1"); py=q("select * from pay where active=1")
    return page("""{% for b in bl %}{% if b.kind=='hero' %}<div class="hero"><h1>{{b.title}}</h1><p class=m>{{b.body}}</p>{% if b.btn %}<a class=b href="{{b.link}}">{{b.btn}}</a>{% endif %}</div>
    {% elif b.kind=='feature' %}<div class=card><h3>{{b.title}}</h3><p class=m>{{b.body}}</p>{% if b.btn %}<a class=b href="{{b.link}}">{{b.btn}}</a>{% endif %}</div>
    {% else %}<div class=card><h3>{{b.title}}</h3><p>{{b.body}}</p>{% if b.btn %}<a class="b" href="{{b.link}}">{{b.btn}}</a>{% endif %}</div>{% endif %}{% endfor %}
    <h2>Planes</h2><div class=grid>{% for p in pl %}<div class=card><h3>{{p.name}}</h3><h2>{{p.price}} <small>/{{p.period}}</small></h2><p>{{p.features|replace('\\n','<br>')|safe}}</p><a class=b href=/register>Elegir</a></div>{% endfor %}</div>
    <div class=card><h3>Soporte</h3><p>{{s.support_info}}<br>{{s.support_email}} {{s.support_whatsapp}}</p></div>""".replace("{% for b in bl %}","{% set bl=q('select * from blocks where visible=1 order by pos') %}{% set pl=q('select * from plans where active=1') %}{% for b in bl %}"))
@app.route("/register",methods=["GET","POST"])
def register():
    m=None
    if request.method=="POST":
        e=request.form["email"].strip().lower(); p=request.form["pw"]
        if not (e.endswith("@gmail.com") or e.endswith(("@icloud.com","@me.com","@mac.com"))): m="Solo Gmail o iCloud."
        elif len(p)<8: m="La contraseña requiere mínimo 8 caracteres."
        else:
            u=q("select * from users where email=?",(e,),one=True)
            if u and u["verified"]: m="Este correo ya tiene cuenta. Inicia sesión o recupera tu contraseña."
            else:
                if not u: q("insert into users(email,pw,created) values(?,?,?)",(e,H(p),datetime.utcnow().isoformat()),commit=True)
                else: q("update users set pw=? where email=?",(H(p),e),commit=True)
                sendcode(e); session["pending"]=e; return redirect("/verify")
    return page("""<div class=card><h2>Crear cuenta</h2><form method=post><input name=email type=email placeholder="correo Gmail o iCloud" required><input name=pw type=password placeholder="Contraseña (8+)" required><button>Enviar código</button></form><p><small>Prueba gratis de 2 días al verificar.</small></p></div>""",m)
@app.route("/verify",methods=["GET","POST"])
def verify():
    e=session.get("pending"); m=None
    if not e: return redirect("/register")
    if request.method=="POST":
        if request.form.get("resend"): sendcode(e); m="Código reenviado."
        else:
            u=q("select * from users where email=?",(e,),one=True)
            if u["code"]==request.form["code"].strip() and time.time()<(u["code_exp"] or 0):
                end=(datetime.utcnow()+timedelta(days=int(S().get("trial_days",2)))).isoformat()
                q("update users set verified=1,trial_end=? where id=?",(end,u["id"]),commit=True)
                session.pop("pending"); session["uid"]=u["id"]; return redirect("/dashboard")
            m="Código incorrecto o vencido."
    return page("""<div class=card><h2>Verifica tu correo</h2><form method=post><input name=code inputmode=numeric maxlength=6 placeholder="Código de 6 dígitos"><button>Verificar</button></form><form method=post><input type=hidden name=resend value=1><button class="b g">Reenviar código</button></form></div>""",m)
@app.route("/login",methods=["GET","POST"])
def login():
    m=None
    if request.method=="POST":
        u=q("select * from users where email=?",(request.form["email"].strip().lower(),),one=True)
        if u and u["verified"] and C(u["pw"],request.form["pw"]): session.clear(); session["uid"]=u["id"]; return redirect("/dashboard")
        m="Datos incorrectos."
    return page("""<div class=card><h2>Entrar</h2><form method=post><input name=email type=email placeholder=Correo><input name=pw type=password placeholder=Contraseña><button>Entrar</button></form><p><a href=/forgot>¿Olvidaste tu contraseña?</a></p></div>""",m)
@app.route("/forgot",methods=["GET","POST"])
def forgot():
    m=None
    if request.method=="POST":
        e=request.form["email"].strip().lower(); u=q("select * from users where email=? and verified=1",(e,),one=True)
        if u: sendcode(e)
        session["reset"]=e; return redirect("/reset")
    return page("""<div class=card><h2>Recuperar</h2><form method=post><input name=email type=email placeholder=Correo><button>Enviar código</button></form></div>""")
@app.route("/reset",methods=["GET","POST"])
def reset():
    e=session.get("reset"); m=None
    if not e: return redirect("/forgot")
    if request.method=="POST":
        u=q("select * from users where email=?",(e,),one=True)
        if u and u["code"]==request.form["code"].strip() and time.time()<(u["code_exp"] or 0) and len(request.form["pw"])>=8:
            q("update users set pw=?,code=null where id=?",(H(request.form["pw"]),u["id"]),commit=True); session.pop("reset"); return redirect("/login")
        m="Código inválido o contraseña corta."
    return page("""<div class=card><h2>Nueva contraseña</h2><form method=post><input name=code placeholder="Código del correo"><input name=pw type=password placeholder="Nueva contraseña"><button>Cambiar</button></form></div>""",m)
@app.route("/logout")
def logout(): session.clear(); return redirect("/")
def trial_left(u):
    return max(0,(datetime.fromisoformat(u["trial_end"])-datetime.utcnow()).total_seconds())/86400
def test_broker(d):
    # Punto de integración: usar MetaApi (metaapi.cloud) u otro puente MT4/MT5 para validar login/password/server reales.
    tok=os.environ.get("METAAPI_TOKEN")
    if not (d.get("login") and d.get("password") and d.get("server")): return False,"Faltan número de cuenta, contraseña o servidor."
    if not tok: return False,"Puente MT4/MT5 no configurado (define METAAPI_TOKEN). Conexión no verificada."
    import urllib.request
    try:
        req=urllib.request.Request("https://mt-provisioning-api-v1.agiliumtrade.agiliumtrade.ai/users/current/accounts",data=json.dumps({"name":"test-"+d["login"],"login":d["login"],"password":d["password"],"server":d["server"],"platform":d.get("platform","mt5"),"magic":0,"type":"cloud-g2"}).encode(),headers={"auth-token":tok,"Content-Type":"application/json"})
        urllib.request.urlopen(req,timeout=20); return True,"Conexión aceptada por el puente."
    except Exception as ex: return False,f"Falló: {ex}"
@app.route("/api/broker/test",methods=["POST"])
@need
def bt(u):
    ok,m=test_broker(request.json); return jsonify(ok=ok,msg=m)
@app.route("/api/broker/add",methods=["POST"])
@need
def ba(u):
    d=request.json; ok,m=test_broker(d)
    if not ok: return jsonify(ok=False,msg="Prueba la conexión antes de guardar. "+m)
    q("insert into brokers(uid,role,kind,broker,login,server,status,created) values(?,?,?,?,?,?,?,?)",(u["id"],d["role"],d["kind"],d["broker"],d["login"],d["server"],"conectado",datetime.utcnow().isoformat()),commit=True); return jsonify(ok=True,msg="Guardada")
@app.route("/dashboard",methods=["GET","POST"])
@need
def dash(u):
    if request.method=="POST":
        f=request.form
        if f.get("del"): q("delete from brokers where id=? and uid=?",(f["del"],u["id"]),commit=True)
        elif f.get("master"): q("insert into copy(uid,master,slave,mode,value,mult,sl,tp,reverse,active) values(?,?,?,?,?,?,?,?,?,1)",(u["id"],f["master"],f["slave"],f["mode"],f["value"] or 0,f["mult"] or 1,f["sl"] or 0,f["tp"] or 0,1 if f.get("reverse") else 0),commit=True)
        elif f.get("toggle"): q("update copy set active=1-active where id=? and uid=?",(f["toggle"],u["id"]),commit=True)
        return redirect("/dashboard")
    br=q("select * from brokers where uid=?",(u["id"],)); cp=q("select * from copy where uid=?",(u["id"],)); left=trial_left(u)
    pl=q("select * from plans where active=1"); py=q("select * from pay where active=1")
    return render_template_string(BASE,s=S(),msg=None,body=render_template_string(DASH,br=br,cp=cp,left=left,pl=pl,py=py,s=S()))
DASH=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"dash.html")).read() if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)),"dash.html")) else ""
@app.route("/api/support",methods=["POST"])
def sup():
    t=request.json.get("q","").lower(); s=S()
    for r in q("select * from faq"):
        if any(k.strip() and k.strip() in t for k in r["kw"].split(",")): return jsonify(a=r["answer"])
    return jsonify(a=f"No encontré respuesta exacta. Escríbenos: {s['support_email']} {s['support_whatsapp']}")
# ---------- ADMIN ----------
@app.route("/admin/login",methods=["GET","POST"])
def alogin():
    m=None
    if request.method=="POST":
        a=q("select * from admin",one=True)
        if request.form["user"]==a["user"] and C(a["pw"],request.form["pw"]): session.clear(); session["admin"]=1; return redirect("/admin")
        m="Datos incorrectos."
    return page("""<div class=card><h2>Acceso propietario</h2><form method=post><input name=user placeholder=Usuario><input name=pw type=password placeholder=Contraseña><button>Entrar</button></form></div>""",m)
@app.route("/admin",methods=["GET","POST"])
@adm
def admin():
    f=request.form
    if request.method=="POST":
        a=f.get("a")
        if a=="settings":
            for k,v in f.items():
                if k!="a": q("insert or replace into settings values(?,?)",(k,v),commit=True)
        elif a=="cred":
            q("update admin set user=?,pw=?",(f["user"],H(f["pw"])),commit=True) if len(f["pw"])>=8 else None
        elif a=="block_add": q("insert into blocks(pos,kind,title,body,btn,link) values((select coalesce(max(pos),0)+1 from blocks),?,?,?,?,?)",(f["kind"],f["title"],f["body"],f["btn"],f["link"]),commit=True)
        elif a=="block_save": q("update blocks set kind=?,title=?,body=?,btn=?,link=?,visible=? where id=?",(f["kind"],f["title"],f["body"],f["btn"],f["link"],1 if f.get("visible") else 0,f["id"]),commit=True)
        elif a=="block_del": q("delete from blocks where id=?",(f["id"],),commit=True)
        elif a in("up","down"):
            b=q("select * from blocks where id=?",(f["id"],),one=True)
            o=q("select * from blocks where pos"+("<" if a=="up" else ">")+"? order by pos"+(" desc" if a=="up" else "")+" limit 1",(b["pos"],),one=True)
            if o: q("update blocks set pos=? where id=?",(o["pos"],b["id"])); q("update blocks set pos=? where id=?",(b["pos"],o["id"]),commit=True)
        elif a=="pay_add": q("insert into pay(kind,label,detail,link) values(?,?,?,?)",(f["kind"],f["label"],f["detail"],f["link"]),commit=True)
        elif a=="pay_del": q("delete from pay where id=?",(f["id"],),commit=True)
        elif a=="plan_add": q("insert into plans(name,price,period,features) values(?,?,?,?)",(f["name"],f["price"],f["period"],f["features"]),commit=True)
        elif a=="plan_del": q("delete from plans where id=?",(f["id"],),commit=True)
        elif a=="faq_add": q("insert into faq(kw,answer) values(?,?)",(f["kw"],f["answer"]),commit=True)
        elif a=="faq_del": q("delete from faq where id=?",(f["id"],),commit=True)
        return redirect("/admin")
    st=dict(total=q("select count(*) c from users",one=True)["c"],ver=q("select count(*) c from users where verified=1",one=True)["c"])
    return render_template_string(BASE,s=S(),msg=None,body=render_template_string(ADMIN,st=st,bl=q("select * from blocks order by pos"),py=q("select * from pay"),pl=q("select * from plans"),fq=q("select * from faq"),s=S(),us=q("select email,verified,trial_end,created from users order by id desc limit 100"),session=session))
_d=os.path.dirname(os.path.abspath(__file__))
ADMIN=open(os.path.join(_d,"admin.html")).read()
init()
if __name__=="__main__": app.run("0.0.0.0",int(os.environ.get("PORT",8000)))
