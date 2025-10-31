from flask import Flask, render_template_string, request, redirect, session, url_for, flash
from supabase import create_client, Client, PostgrestAPIError, AuthApiError
from dotenv import load_dotenv
import os

# =========================
# Configuración básica
# =========================
load_dotenv()

def env_ok():
    return bool(os.getenv("SUPABASE_URL")) and bool(os.getenv("SUPABASE_KEY"))

def get_supabase() -> Client:
    # Crea el cliente solo cuando hay variables (evita crash en import)
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY")
    if not url or not key:
        return None
    return create_client(url, key)

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "change-me")

# =========================
# Templates
# =========================

TEMPLATE_ENV_MISSING = """
<!DOCTYPE html><html lang="es"><head><meta charset="UTF-8"><title>Config requerida</title>
<style>body{font-family:Arial;background:#f6f7fb;margin:40px}code{background:#eee;padding:2px 4px;border-radius:4px}</style>
</head><body>
<h2>Faltan variables de entorno en Render</h2>
<p>Debes configurar en <b>Render → Settings → Environment</b>:</p>
<ul>
  <li><code>SUPABASE_URL</code> = https://xxxxx.supabase.co</li>
  <li><code>SUPABASE_KEY</code> = ANON (public) key de tu proyecto</li>
  <li><code>FLASK_SECRET_KEY</code> = cadena aleatoria</li>
</ul>
<p>Después haz <i>Manual Deploy → Clear build cache & deploy</i> y vuelve a intentar.</p>
<p><a href="/envcheck">Verificar estado de variables</a></p>
</body></html>
"""

TEMPLATE_LOGIN = """
<!DOCTYPE html><html lang="es"><head><meta charset="UTF-8"><title>Login</title>
<style>
body { font-family: Arial; background: #f6f7fb; display: flex; justify-content: center; align-items: center; height: 100vh; }
form { background: white; padding: 30px; border-radius: 10px; box-shadow: 0 0 10px #ccc; }
input { display: block; margin: 10px 0; padding: 8px; width: 250px; }
button { padding: 8px 15px; background: #007bff; color: white; border: none; border-radius: 4px; cursor: pointer; }
a { color:#007bff; text-decoration:none; }
</style></head>
<body>
<form method="POST" action="/login">
  <h2>Sistema de registro de tareas</h2>
  <h4>Iniciar sesión</h4>
  <input type="email" name="email" placeholder="Correo electrónico" required>
  <input type="password" name="password" placeholder="Contraseña" required>
  <button type="submit">Entrar</button>
  <p>¿No tienes cuenta? <a href="/register">Regístrate</a></p>
  {% if error %}<p style="color:red;">{{error}}</p>{% endif %}
  {% with messages = get_flashed_messages(with_categories=true) %}
    {% for category, message in messages %}
      <p style="color:{{'green' if category == 'success' else 'red'}};">{{ message }}</p>
    {% endfor %}
  {% endwith %}
</form></body></html>
"""

TEMPLATE_REGISTER = """
<!DOCTYPE html><html lang="es"><head><meta charset="UTF-8"><title>Registro</title>
<style>
body { font-family: Arial; background: #f6f7fb; display: flex; justify-content: center; align-items: center; height: 100vh; }
form { background: white; padding: 30px; border-radius: 10px; box-shadow: 0 0 10px #ccc; }
input { display: block; margin: 10px 0; padding: 8px; width: 250px; }
button { padding: 8px 15px; background: #28a745; color: white; border: none; border-radius: 4px; cursor: pointer; }
a { color:#007bff; text-decoration:none; }
</style></head>
<body>
<form method="POST" action="/register">
  <h2>Crear cuenta</h2>
  <input type="email" name="email" placeholder="Correo electrónico" required>
  <input type="password" name="password" placeholder="Contraseña" required>
  <button type="submit">Registrarme</button>
  <p><a href="/login">Volver al login</a></p>
  {% if error %}<p style="color:red;">{{error}}</p>{% endif %}
</form></body></html>
"""

TEMPLATE_TASKS = """
<!DOCTYPE html><html lang="es"><head><meta charset="UTF-8"><title>Tareas</title>
<style>
body { font-family: Arial; background: #f6f7fb; margin: 40px; }
h1 { color: #333; }
form { margin-bottom: 20px; }
input[type=text] { padding: 8px; width: 300px; }
button { padding: 8px 15px; background: #007bff; color: white; border: none; cursor: pointer; border-radius: 4px; }
button:hover { background: #0056b3; }
table { width: 100%; border-collapse: collapse; margin-top: 20px; background: white; }
th, td { padding: 10px; border-bottom: 1px solid #ddd; text-align: left; }
tr:hover { background: #f1f1f1; }
a { color:#007bff; text-decoration:none; }
</style></head>
<body>
  {% with messages = get_flashed_messages(with_categories=true) %}
    {% for category, message in messages %}
      <p style="color:{{'green' if category == 'success' else 'red'}};">{{ message }}</p>
    {% endfor %}
  {% endwith %}
  <h1>Tareas de {{email}}</h1>
  <form method="POST" action="/add">
    <input type="text" name="title" placeholder="Nueva tarea..." required>
    <button type="submit">Agregar</button>
  </form>
  <table>
    <tr><th>ID</th><th>Título</th><th>Estado</th><th>Acción</th></tr>
    {% for t in tasks %}
    <tr>
        <td>{{t['id']}}</td>
        <td>{{t['title']}}</td>
        <td>{{"✔️" if t['done'] else "❌"}}</td>
        <td>
            {% if not t['done'] %}
                <a href="/edit/{{t['id']}}">Editar</a> |
                <a href="/done/{{t['id']}}">Marcar completada</a>
            {% else %}
                <a href="/delete/{{t['id']}}">Eliminar</a>
            {% endif %}
        </td>
    </tr>
    {% endfor %}
  </table>
  <p><a href="/logout">Cerrar sesión</a></p>
</body></html>
"""

TEMPLATE_EDIT = """
<!DOCTYPE html><html lang="es"><head><meta charset="UTF-8"><title>Editar tarea</title>
<style>
body { font-family: Arial; background:#f6f7fb; display:flex; justify-content:center; align-items:center; height:100vh; margin:0; }
form { background:white; padding:30px; border-radius:10px; box-shadow:0 0 10px #ccc; width:360px; }
input { display:block; width:100%; padding:8px; margin:8px 0; }
button { padding:8px 15px; border:none; border-radius:4px; cursor:pointer; }
.btn { background:#007bff; color:white; }
a { color:#007bff; text-decoration:none; }
</style></head>
<body>
<form method="POST" action="/edit/{{task['id']}}">
  <h3>Editar tarea</h3>
  <label>Título</label>
  <input type="text" name="title" value="{{task['title']}}" required>
  <button class="btn" type="submit">Guardar</button>
  <a href="/">Cancelar</a>
</form>
</body></html>
"""

# =========================
# Rutas de diagnóstico
# =========================

@app.route("/healthz")
def healthz():
    return "ok", 200

@app.route("/envcheck")
def envcheck():
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY")
    have_url = "✅" if url else "❌"
    have_key = "✅" if key else "❌"
    return f"SUPABASE_URL: {have_url}<br>SUPABASE_KEY: {have_key}<br>FLASK_SECRET_KEY: {'✅' if os.getenv('FLASK_SECRET_KEY') else '❌'}", 200

# =========================
# Rutas de la app
# =========================

@app.route("/")
def home():
    if not env_ok():
        return render_template_string(TEMPLATE_ENV_MISSING)
    if "user_id" not in session:
        return redirect("/login")
    user_id = session["user_id"]
    user_email = session["user_email"]
    client = get_supabase()
    res = client.table("tasks").select("*").eq("user_id", user_id).order("id").execute()
    return render_template_string(TEMPLATE_TASKS, tasks=res.data or [], email=user_email)

@app.route("/login", methods=["GET", "POST"])
def login():
    if not env_ok():
        return render_template_string(TEMPLATE_ENV_MISSING)
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]
        try:
            client = get_supabase()
            result = client.auth.sign_in_with_password({"email": email, "password": password})
            if result.user:
                session["user_id"] = result.user.id
                session["user_email"] = result.user.email
                return redirect("/")
            return render_template_string(TEMPLATE_LOGIN, error="Credenciales incorrectas.")
        except AuthApiError as e:
            return render_template_string(TEMPLATE_LOGIN, error=getattr(e, "message", str(e)))
        except Exception as e:
            return render_template_string(TEMPLATE_LOGIN, error=f"Error inesperado: {e}")
    return render_template_string(TEMPLATE_LOGIN)

@app.route("/register", methods=["GET", "POST"])
def register():
    if not env_ok():
        return render_template_string(TEMPLATE_ENV_MISSING)
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]
        try:
            client = get_supabase()
            result = client.auth.sign_up({"email": email, "password": password})
            if result.user:
                flash("¡Registro exitoso! Ahora puedes iniciar sesión.", "success")
                return redirect(url_for("login"))
            else:
                flash("No se pudo completar el registro. Inténtalo de nuevo.", "error")
        except (AuthApiError, Exception) as e:
            return render_template_string(TEMPLATE_REGISTER, error=str(e))
    return render_template_string(TEMPLATE_REGISTER)

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

# CREATE
@app.route("/add", methods=["POST"])
def add():
    if not env_ok():
        return render_template_string(TEMPLATE_ENV_MISSING)
    if "user_id" not in session:
        return redirect("/login")
    title = request.form["title"].strip()
    if not title:
        flash("El título no puede estar vacío.", "error")
        return redirect("/")
    user_id = session["user_id"]
    try:
        client = get_supabase()
        client.table("tasks").insert({
            "title": title,
            "done": False,
            "user_id": user_id
        }).execute()
        flash("Tarea agregada exitosamente.", "success")
    except (PostgrestAPIError, Exception) as e:
        msg = getattr(e, "message", str(e))
        flash(f"Error al agregar la tarea: {msg}", "error")
    return redirect("/")

# UPDATE (mostrar formulario)
@app.route("/edit/<int:task_id>", methods=["GET"])
def edit_form(task_id):
    if not env_ok():
        return render_template_string(TEMPLATE_ENV_MISSING)
    if "user_id" not in session:
        return redirect("/login")
    user_id = session["user_id"]
    client = get_supabase()
    res = client.table("tasks").select("*").eq("id", task_id).eq("user_id", user_id).maybe_single().execute()
    if not res.data:
        flash("Tarea no encontrada.", "error")
        return redirect("/")
    return render_template_string(TEMPLATE_EDIT, task=res.data)

# UPDATE (guardar)
@app.route("/edit/<int:task_id>", methods=["POST"])
def edit_save(task_id):
    if not env_ok():
        return render_template_string(TEMPLATE_ENV_MISSING)
    if "user_id" not in session:
        return redirect("/login")
    user_id = session["user_id"]
    title = request.form["title"].strip()
    if not title:
        flash("El título no puede estar vacío.", "error")
        return redirect(url_for("edit_form", task_id=task_id))
    try:
        client = get_supabase()
        client.table("tasks").update({"title": title}).eq("id", task_id).eq("user_id", user_id).execute()
        flash("Tarea actualizada.", "success")
    except (PostgrestAPIError, Exception) as e:
        flash(f"No se pudo actualizar: {getattr(e,'message',e)}", "error")
    return redirect("/")

# UPDATE (marcar completada)
@app.route("/done/<int:task_id>")
def done(task_id):
    if not env_ok():
        return render_template_string(TEMPLATE_ENV_MISSING)
    if "user_id" not in session:
        return redirect("/login")
    user_id = session["user_id"]
    try:
        client = get_supabase()
        client.table("tasks").update({"done": True}).eq("id", task_id).eq("user_id", user_id).execute()
        flash("Tarea marcada como completada.", "success")
    except (PostgrestAPIError, Exception) as e:
        flash(f"No se pudo actualizar la tarea: {getattr(e, 'message', e)}", "error")
    return redirect("/")

# DELETE
@app.route("/delete/<int:task_id>")
def delete(task_id):
    if not env_ok():
        return render_template_string(TEMPLATE_ENV_MISSING)
    if "user_id" not in session:
        return redirect("/login")
    try:
        user_id = session["user_id"]
        client = get_supabase()
        client.table("tasks").delete().eq("id", task_id).eq("user_id", user_id).execute()
        flash("Tarea eliminada exitosamente.", "success")
    except (PostgrestAPIError, Exception) as e:
        flash(f"No se pudo eliminar la tarea: {getattr(e, 'message', e)}", "error")
    return redirect("/")

# =========================
# Run
# =========================
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
