import requests
from fastapi import FastAPI, HTTPException, Depends, Form, Cookie
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from PIL import Image, ImageDraw, ImageFont
import os
import uuid
import sqlite3
import urllib.parse
import traceback
from datetime import datetime, timedelta, timezone
from werkzeug.security import generate_password_hash, check_password_hash
from jose import JWTError, jwt
from contextlib import contextmanager

# ============================================
# CONFIGURACIÓN
# ============================================
SECRET_KEY = "panda_super_secret_key_2026"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24

DB_NAME = "panda_users.db"

@contextmanager
def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()

def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                hashed_password TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()
        print("✅ Base de datos de usuarios lista")

init_db()

# ============================================
# AUTENTICACIÓN
# ============================================
def verify_password(plain, hashed):
    return check_password_hash(hashed, plain)

def get_password_hash(password):
    return generate_password_hash(password)

def authenticate_user(username, password):
    with get_db() as conn:
        user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if not user:
            return False
        if not verify_password(password, user["hashed_password"]):
            return False
        return user

def create_access_token(data: dict, expires_delta: timedelta = None):
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

async def get_current_user(token: str = Cookie(None)):
    if not token:
        return None
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username = payload.get("sub")
        if username is None:
            return None
    except JWTError:
        return None
    with get_db() as conn:
        user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        return user

# ============================================
# MARCA DE AGUA
# ============================================
WATERMARK_TEXT = "PANDA AI"
WATERMARK_OPACITY = 100
WATERMARK_SIZE = 30

def add_watermark(image):
    if image.mode != "RGBA":
        image = image.convert("RGBA")
    txt_layer = Image.new("RGBA", image.size, (255,255,255,0))
    draw = ImageDraw.Draw(txt_layer)
    font = ImageFont.load_default()
    bbox = draw.textbbox((0,0), WATERMARK_TEXT, font=font)
    tw, th = bbox[2]-bbox[0], bbox[3]-bbox[1]
    margin = 15
    x = image.width - tw - margin
    y = image.height - th - margin
    draw.text((x,y), WATERMARK_TEXT, font=font, fill=(255,255,255,WATERMARK_OPACITY))
    watermarked = Image.alpha_composite(image, txt_layer)
    return watermarked.convert("RGB")

# ============================================
# APP FASTAPI
# ============================================
app = FastAPI(title="PANDA AI")
os.makedirs("generated_web", exist_ok=True)
app.mount("/static", StaticFiles(directory="generated_web"), name="static")

# ============================================
# HTML_LOGIN (premium)
# ============================================
HTML_LOGIN = r"""
<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>PANDA AI • Login</title>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap" rel="stylesheet">
<style>
*{margin:0;padding:0;box-sizing:border-box;font-family:'Inter',sans-serif;}
body{min-height:100vh;display:flex;justify-content:center;align-items:center;overflow:hidden;background:radial-gradient(circle at top left,#ff4fd8 0%,transparent 30%),radial-gradient(circle at top right,#6a5cff 0%,transparent 30%),radial-gradient(circle at bottom,#00d4ff 0%,transparent 30%),#0f172a;position:relative;}
body::before{content:'';position:absolute;width:200%;height:200%;background:radial-gradient(circle,#ffffff22 2px,transparent 2px);background-size:70px 70px;animation:moveBg 30s linear infinite;opacity:.25;}
@keyframes moveBg{0%{transform:translate(0,0);}100%{transform:translate(-200px,-200px);}}
.blob{position:absolute;border-radius:50%;filter:blur(80px);animation:float 10s infinite ease-in-out alternate;}
.blob1{width:300px;height:300px;background:#ff00b8;top:-80px;left:-80px;}
.blob2{width:350px;height:350px;background:#00d9ff;bottom:-120px;right:-100px;animation-delay:2s;}
@keyframes float{from{transform:translateY(0px);}to{transform:translateY(40px);}}
.card{position:relative;z-index:2;width:100%;max-width:430px;padding:40px;border-radius:35px;background:rgba(255,255,255,.08);backdrop-filter:blur(25px);border:1px solid rgba(255,255,255,.15);box-shadow:0 20px 80px rgba(0,0,0,.4),inset 0 0 20px rgba(255,255,255,.05);text-align:center;}
.logo{width:120px;height:120px;margin:auto;margin-bottom:20px;background:linear-gradient(135deg,#ff6ec7,#7d7dff);border-radius:50%;display:flex;justify-content:center;align-items:center;font-size:60px;box-shadow:0 10px 40px rgba(255,0,150,.4);animation:pulse 3s infinite;}
@keyframes pulse{0%{transform:scale(1);}50%{transform:scale(1.05);}100%{transform:scale(1);}}
h1{font-size:34px;font-weight:800;background:linear-gradient(to right,#fff,#90e0ff);-webkit-background-clip:text;-webkit-text-fill-color:transparent;margin-bottom:10px;}
.sub{color:#cbd5e1;margin-bottom:30px;font-size:15px;}
.input-box{position:relative;margin-bottom:16px;}
input{width:100%;padding:16px 20px;border:none;outline:none;border-radius:18px;background:rgba(255,255,255,.08);color:white;font-size:15px;border:1px solid rgba(255,255,255,.1);transition:.3s;}
input:focus{border:1px solid #00d9ff;box-shadow:0 0 20px rgba(0,217,255,.3);transform:scale(1.02);}
button{width:100%;padding:16px;border:none;border-radius:18px;background:linear-gradient(135deg,#ff00aa,#6f6fff,#00d9ff);background-size:300% 300%;color:white;font-size:16px;font-weight:700;cursor:pointer;transition:.3s;animation:gradientMove 5s infinite linear;margin-top:10px;}
button:hover{transform:translateY(-3px);box-shadow:0 15px 35px rgba(0,217,255,.35);}
@keyframes gradientMove{0%{background-position:0%;}100%{background-position:100%;}}
.switch{margin-top:22px;color:#cbd5e1;font-size:14px;}
.switch a{color:#67e8f9;text-decoration:none;font-weight:700;}
@media(max-width:500px){.card{margin:20px;padding:30px;}.logo{width:95px;height:95px;font-size:48px;}h1{font-size:28px;}}
</style>
</head>
<body>
<div class="blob blob1"></div>
<div class="blob blob2"></div>
<div class="card">
<div class="logo">🐼</div>
<h1>PANDA AI</h1>
<p class="sub">Tu estudio creativo de inteligencia artificial</p>
<form action="/login" method="post">
<div class="input-box"><input type="text" name="username" placeholder="Usuario" required></div>
<div class="input-box"><input type="password" name="password" placeholder="Contraseña" required></div>
<button type="submit">✨ Entrar a PANDA AI</button>
</form>
<div class="switch">¿No tienes cuenta? <a href="/register">Crear cuenta</a></div>
</div>
</body>
</html>
"""

# ============================================
# HTML_REGISTER (premium)
# ============================================
HTML_REGISTER = r"""
<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>PANDA AI • Registro</title>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap" rel="stylesheet">
<style>
*{margin:0;padding:0;box-sizing:border-box;font-family:'Inter',sans-serif;}
body{min-height:100vh;display:flex;justify-content:center;align-items:center;overflow:hidden;background:radial-gradient(circle at top left,#ff4fd8 0%,transparent 30%),radial-gradient(circle at top right,#6a5cff 0%,transparent 30%),radial-gradient(circle at bottom,#00d4ff 0%,transparent 30%),#0f172a;position:relative;}
body::before{content:'';position:absolute;width:200%;height:200%;background:radial-gradient(circle,#ffffff22 2px,transparent 2px);background-size:70px 70px;animation:moveBg 35s linear infinite;opacity:.25;}
@keyframes moveBg{0%{transform:translate(0,0);}100%{transform:translate(-250px,-250px);}}
.blob{position:absolute;border-radius:50%;filter:blur(90px);animation:float 10s infinite ease-in-out alternate;}
.blob1{width:320px;height:320px;background:#ff00b8;top:-100px;left:-80px;}
.blob2{width:370px;height:370px;background:#00d9ff;bottom:-120px;right:-120px;animation-delay:2s;}
@keyframes float{from{transform:translateY(0px);}to{transform:translateY(40px);}}
.card{position:relative;z-index:2;width:100%;max-width:450px;padding:42px;border-radius:36px;background:rgba(255,255,255,.08);backdrop-filter:blur(25px);border:1px solid rgba(255,255,255,.15);box-shadow:0 20px 80px rgba(0,0,0,.4),inset 0 0 20px rgba(255,255,255,.05);text-align:center;}
.logo{width:120px;height:120px;margin:auto;margin-bottom:20px;background:linear-gradient(135deg,#ff6ec7,#7d7dff);border-radius:50%;display:flex;justify-content:center;align-items:center;font-size:60px;box-shadow:0 10px 40px rgba(255,0,150,.4);animation:pulse 3s infinite;}
@keyframes pulse{0%{transform:scale(1);}50%{transform:scale(1.06);}100%{transform:scale(1);}}
h1{font-size:34px;font-weight:800;background:linear-gradient(to right,#fff,#90e0ff);-webkit-background-clip:text;-webkit-text-fill-color:transparent;margin-bottom:10px;}
.sub{color:#cbd5e1;margin-bottom:28px;font-size:15px;}
.input-box{margin-bottom:16px;}
input{width:100%;padding:16px 20px;border:none;outline:none;border-radius:18px;background:rgba(255,255,255,.08);color:white;font-size:15px;border:1px solid rgba(255,255,255,.1);transition:.3s;}
input:focus{border:1px solid #00d9ff;box-shadow:0 0 20px rgba(0,217,255,.3);transform:scale(1.02);}
button{width:100%;padding:16px;border:none;border-radius:18px;background:linear-gradient(135deg,#ff00aa,#6f6fff,#00d9ff);background-size:300% 300%;color:white;font-size:16px;font-weight:700;cursor:pointer;transition:.3s;animation:gradientMove 5s infinite linear;margin-top:10px;}
button:hover{transform:translateY(-3px);box-shadow:0 15px 35px rgba(0,217,255,.35);}
@keyframes gradientMove{0%{background-position:0%;}100%{background-position:100%;}}
.switch{margin-top:22px;color:#cbd5e1;font-size:14px;}
.switch a{color:#67e8f9;text-decoration:none;font-weight:700;}
@media(max-width:500px){.card{margin:20px;padding:30px;}.logo{width:95px;height:95px;font-size:48px;}h1{font-size:28px;}}
</style>
</head>
<body>
<div class="blob blob1"></div>
<div class="blob blob2"></div>
<div class="card">
<div class="logo">🐼</div>
<h1>Únete a PANDA AI</h1>
<p class="sub">Crea imágenes increíbles con inteligencia artificial</p>
<form action="/register" method="post">
<div class="input-box"><input type="text" name="username" placeholder="Usuario" required></div>
<div class="input-box"><input type="email" name="email" placeholder="Correo electrónico" required></div>
<div class="input-box"><input type="password" name="password" placeholder="Contraseña" required></div>
<button type="submit">🚀 Crear cuenta</button>
</form>
<div class="switch">¿Ya tienes cuenta? <a href="/login">Iniciar sesión</a></div>
</div>
</body>
</html>
"""

# ============================================
# HTML_GENERATOR (completo: opciones avanzadas + editor)
# ============================================
HTML_GENERATOR = r"""
<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, user-scalable=yes">
<title>PANDA AI Studio</title>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">
<style>
*{margin:0;padding:0;box-sizing:border-box;font-family:'Inter',sans-serif;}
body{background:#0b1020;overflow:hidden;color:white;}
.bg{position:fixed;width:100%;height:100%;background:radial-gradient(circle at top left,#ff00aa55,transparent 30%),radial-gradient(circle at top right,#00d9ff55,transparent 30%),radial-gradient(circle at bottom,#7d7dff55,transparent 30%),#0b1020;z-index:-3;}
.particles{position:fixed;inset:0;background-image:radial-gradient(#ffffff18 1px,transparent 1px);background-size:40px 40px;animation:moveBg 30s linear infinite;z-index:-2;}
@keyframes moveBg{from{transform:translate(0,0);}to{transform:translate(-100px,-100px);}}
.layout{display:flex;height:100vh;}
.sidebar{width:380px;background:rgba(255,255,255,.05);backdrop-filter:blur(20px);border-right:1px solid rgba(255,255,255,.08);padding:20px;overflow:auto;}
.logo{display:flex;align-items:center;gap:14px;margin-bottom:25px;}
.logo-icon{width:60px;height:60px;border-radius:50%;background:linear-gradient(135deg,#ff00aa,#00d9ff);display:flex;align-items:center;justify-content:center;font-size:28px;box-shadow:0 10px 30px rgba(0,217,255,.25);}
.logo h1{font-size:26px;font-weight:800;background:linear-gradient(to right,#fff,#89e9ff);-webkit-background-clip:text;-webkit-text-fill-color:transparent;}
.tabs{display:flex;gap:8px;margin-bottom:20px;background:rgba(255,255,255,.03);padding:5px;border-radius:50px;}
.tab{flex:1;text-align:center;padding:8px;border-radius:40px;cursor:pointer;transition:.2s;font-weight:600;background:transparent;color:#b0c4de;}
.tab.active{background:linear-gradient(135deg,#ff00aa,#00d9ff);color:white;box-shadow:0 5px 15px rgba(0,217,255,.2);}
.label{font-size:12px;margin:12px 0 6px;font-weight:700;color:#9aefff;text-transform:uppercase;}
textarea,select,input[type="text"],input[type="number"]{width:100%;border:none;outline:none;border-radius:16px;padding:12px;background:rgba(255,255,255,.06);color:white;margin-bottom:12px;border:1px solid rgba(255,255,255,.08);}
textarea{height:100px;resize:none;}
textarea:focus,select:focus,input:focus{border:1px solid #00d9ff;box-shadow:0 0 20px rgba(0,217,255,.15);}
.row{display:flex;gap:12px;margin-bottom:12px;}
.row .col{flex:1;}
button{width:100%;padding:14px;border:none;border-radius:18px;font-weight:700;font-size:15px;cursor:pointer;transition:.25s;}
.generate-btn{background:linear-gradient(135deg,#ff00aa,#00d9ff);color:white;margin-bottom:12px;}
.generate-btn:hover{transform:translateY(-2px);box-shadow:0 10px 20px rgba(0,217,255,.2);}
.logout-btn{background:#1f2937;color:white;text-decoration:none;display:block;text-align:center;padding:12px;border-radius:16px;margin-top:20px;}
.progress-bar{width:100%;height:4px;background:rgba(255,255,255,.1);border-radius:2px;margin-top:12px;overflow:hidden;}
.progress-fill{width:0%;height:100%;background:linear-gradient(90deg,#ff00aa,#00d9ff);transition:width 0.3s;}
.main{flex:1;display:flex;justify-content:center;align-items:center;padding:20px;overflow:auto;}
.result-box{width:100%;max-width:900px;background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.08);backdrop-filter:blur(20px);border-radius:30px;padding:25px;text-align:center;}
.empty{padding:60px 20px;color:#b7bfd3;}
.empty i{font-size:70px;margin-bottom:15px;background:linear-gradient(135deg,#ff00aa,#00d9ff);-webkit-background-clip:text;-webkit-text-fill-color:transparent;}
.result-box img{max-width:100%;border-radius:20px;box-shadow:0 20px 50px rgba(0,0,0,.4);}
.download{display:inline-block;margin-top:15px;padding:12px 25px;border-radius:16px;background:linear-gradient(135deg,#ff00aa,#00d9ff);color:white;text-decoration:none;font-weight:700;}
.loader{display:none;width:50px;height:50px;border-radius:50%;border:4px solid rgba(255,255,255,.1);border-top:4px solid #00d9ff;margin:20px auto;animation:spin 1s linear infinite;}
@keyframes spin{to{transform:rotate(360deg);}}
.editor-controls{display:flex;flex-wrap:wrap;gap:12px;margin:15px 0;justify-content:center;}
.ctrl-group{flex:1;min-width:120px;text-align:left;}
.ctrl-group .label{font-size:11px;margin:0 0 4px;}
canvas{max-width:100%;border-radius:20px;box-shadow:0 10px 30px rgba(0,0,0,.3);}
@media(max-width:800px){.layout{flex-direction:column;overflow:auto;}.sidebar{width:100%;}.main{padding:15px;}}
</style>
</head>
<body>
<div class="bg"></div>
<div class="particles"></div>
<div class="layout">
<div class="sidebar">
<div class="logo">
<div class="logo-icon">🐼</div>
<div><h1>PANDA AI</h1><p style="opacity:.7">Creative Studio</p></div>
</div>
<div class="tabs">
<div class="tab active" data-tab="gen">✨ Generar</div>
<div class="tab" data-tab="edit">✏️ Editar imagen</div>
</div>

<!-- PANEL GENERAR -->
<div id="panelGen" style="display:block;">
<div class="label">🎨 Prompt</div>
<textarea id="prompt" placeholder="Describe la imagen..."></textarea>
<div class="label">🚫 Negative prompt</div>
<input type="text" id="negative" placeholder="feo, borroso, malas manos">
<div class="row">
<div class="col"><div class="label">📏 Resolución</div><select id="resolution"><option value="512x512">512x512</option><option value="768x768">768x768</option><option value="1024x1024" selected>1024x1024</option><option value="1024x768">1024x768</option><option value="768x1024">768x1024</option></select></div>
<div class="col"><div class="label">🤖 Modelo</div><select id="model"><option value="flux">Flux</option><option value="turbo">Turbo</option><option value="sdxl">SDXL</option></select></div>
</div>
<div class="row">
<div class="col"><div class="label">⚙️ Pasos (steps)</div><input type="number" id="steps" min="20" max="50" value="30"></div>
<div class="col"><div class="label">🎚️ Guidance</div><input type="number" id="guidance" step="0.5" min="1" max="20" value="7.5"></div>
</div>
<div class="row">
<div class="col"><div class="label">🖼️ Cantidad</div><select id="quantity"><option value="1">1</option><option value="2">2</option><option value="4">4</option></select></div>
<div class="col"><div class="label">💾 Formato</div><select id="format"><option value="png">PNG</option><option value="jpg">JPG</option></select></div>
</div>
<button id="generateBtn" class="generate-btn">✨ Generar Imagen</button>
<div class="progress-bar"><div class="progress-fill" id="progressFill"></div></div>
<div id="genStatus" style="font-size:12px; margin-top:8px; text-align:center;"></div>
<button id="randomPromptBtn" style="background:#1f2937; margin-top:10px;">🎲 Prompt aleatorio</button>
<div style="display:flex; flex-wrap:wrap; gap:8px; margin-top:15px;">
<span class="example" data-prompt="a cute panda eating bamboo, digital art">🐼 Panda</span>
<span class="example" data-prompt="cyberpunk city with neon lights, rain, 4k">🌃 Cyberpunk</span>
<span class="example" data-prompt="a dragon in a magical forest, fantasy">🐉 Dragón</span>
</div>
<a href="/logout" class="logout-btn">Cerrar sesión</a>
</div>

<!-- PANEL EDITAR -->
<div id="panelEdit" style="display:none;">
<div class="label">📷 Subir imagen</div>
<input type="file" id="uploadImage" accept="image/*">
<div class="label" style="margin-top:15px;">✏️ Añadir texto</div>
<input type="text" id="editText" placeholder="Escribe aquí...">
<div class="editor-controls">
<div class="ctrl-group"><div class="label">Color</div><input type="color" id="textColor" value="#ffffff"></div>
<div class="ctrl-group"><div class="label">Tamaño</div><input type="range" id="textSize" min="12" max="80" value="24"></div>
<div class="ctrl-group"><div class="label">Fuente</div><select id="fontFamily"><option value="Arial">Arial</option><option value="Verdana">Verdana</option><option value="Courier New">Courier New</option><option value="Georgia">Georgia</option><option value="Impact">Impact</option></select></div>
</div>
<button id="addTextBtn" class="generate-btn" style="margin-bottom:10px;">➕ Agregar texto</button>
<button id="downloadEditedBtn" class="generate-btn" style="background:#1f2937;">⬇️ Descargar imagen editada</button>
<div style="margin-top:15px;font-size:12px;color:#9aefff;">* Arrastra el texto sobre la imagen para moverlo</div>
<a href="/logout" class="logout-btn">Cerrar sesión</a>
</div>
</div>

<div class="main">
<div class="result-box">
<div id="loader" class="loader"></div>
<div id="result">
<div class="empty"><i class="fa-solid fa-image"></i><h2>Tu imagen aparecerá aquí</h2><p>Configura los parámetros y genera</p></div>
</div>
<div id="editorArea" style="display:none;">
<canvas id="editorCanvas" width="600" height="400" style="max-width:100%; background:#1e2a3a; border-radius:20px;"></canvas>
</div>
</div>
</div>
</div>

<script>
// TABS
const tabGen = document.querySelector('.tab[data-tab="gen"]');
const tabEdit = document.querySelector('.tab[data-tab="edit"]');
const panelGen = document.getElementById('panelGen');
const panelEdit = document.getElementById('panelEdit');
const resultDiv = document.getElementById('result');
const editorArea = document.getElementById('editorArea');
const loader = document.getElementById('loader');

tabGen.onclick = ()=>{
tabGen.classList.add('active');
tabEdit.classList.remove('active');
panelGen.style.display='block';
panelEdit.style.display='none';
resultDiv.style.display='block';
editorArea.style.display='none';
};
tabEdit.onclick = ()=>{
tabEdit.classList.add('active');
tabGen.classList.remove('active');
panelGen.style.display='none';
panelEdit.style.display='block';
resultDiv.style.display='none';
editorArea.style.display='block';
initCanvas();
};

// GENERADOR
const generateBtn = document.getElementById('generateBtn');
const promptField = document.getElementById('prompt');
const negativeField = document.getElementById('negative');
const resolutionSelect = document.getElementById('resolution');
const modelSelect = document.getElementById('model');
const stepsInput = document.getElementById('steps');
const guidanceInput = document.getElementById('guidance');
const quantitySelect = document.getElementById('quantity');
const formatSelect = document.getElementById('format');
const progressFill = document.getElementById('progressFill');
const genStatus = document.getElementById('genStatus');
const randomPromptBtn = document.getElementById('randomPromptBtn');

const randomPrompts = [
"a magical forest with glowing mushrooms, ethereal light, fantasy art",
"steampunk airship flying over a Victorian city, detailed, cinematic",
"a futuristic cyborg ninja, neon lights, rain, 4k",
"a cat wizard casting a spell, cute, fantasy, vibrant colors",
"underwater city with bioluminescent creatures, sci-fi, dreamy",
"a surreal desert with floating islands and waterfalls, hyperrealistic"
];
randomPromptBtn.onclick = ()=>{
const idx = Math.floor(Math.random()*randomPrompts.length);
promptField.value = randomPrompts[idx];
};
document.querySelectorAll('.example').forEach(el=>{
el.onclick = ()=>{ promptField.value = el.dataset.prompt; };
});

async function generateImage(){
const prompt = promptField.value.trim();
if(!prompt){ alert("Escribe un prompt"); return; }
const negative = negativeField.value.trim();
const resolution = resolutionSelect.value.split('x');
const width = parseInt(resolution[0]);
const height = parseInt(resolution[1]);
const model = modelSelect.value;
const steps = parseInt(stepsInput.value);
const guidance = parseFloat(guidanceInput.value);
const quantity = parseInt(quantitySelect.value);
const format = formatSelect.value;

generateBtn.disabled = true;
loader.style.display = 'block';
resultDiv.innerHTML = '';
genStatus.innerText = `Generando 0/${quantity}...`;
progressFill.style.width = '0%';
let allImages = [];
for(let i=0; i<quantity; i++){
genStatus.innerText = `Generando ${i+1}/${quantity}...`;
progressFill.style.width = `${((i)/quantity)*100}%`;
try{
const payload = {
prompt: prompt,
negative_prompt: negative,
width: width,
height: height,
model: model,
steps: steps,
guidance: guidance,
seed: Math.floor(Math.random()*1000000)
};
const res = await fetch('/generar',{
method:'POST',
headers:{'Content-Type':'application/json'},
body:JSON.stringify(payload)
});
const data = await res.json();
if(data.imagen_url){
allImages.push(data.imagen_url);
addToHistory(data.imagen_url);
} else { allImages.push(null); }
}catch(e){ allImages.push(null); }
}
progressFill.style.width = '100%';
genStatus.innerText = 'Completado!';
generateBtn.disabled = false;
loader.style.display = 'none';
if(allImages.length>0 && allImages[0]){
if(allImages.length===1){
resultDiv.innerHTML = `<img src="${allImages[0]}"><br><a href="${allImages[0]}" download class="download">⬇ Descargar (${format.toUpperCase()})</a>`;
} else {
let gallery = '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:15px;">';
allImages.forEach(url=>{
if(url) gallery += `<div><img src="${url}" style="width:100%; border-radius:15px;"><br><a href="${url}" download style="color:#00d9ff;">Descargar</a></div>`;
});
gallery += '</div>';
resultDiv.innerHTML = gallery;
}
} else {
resultDiv.innerHTML = '<h3>Error generando imágenes</h3>';
}
setTimeout(()=>{ progressFill.style.width = '0%'; genStatus.innerText = ''; }, 2000);
}
generateBtn.onclick = generateImage;

let historyList = [];
function addToHistory(url){
if(!historyList.includes(url)){
historyList.unshift(url);
if(historyList.length>12) historyList.pop();
}
}

// EDITOR
let canvas, ctx, img, textObjects = [];
let currentDragIndex = -1, dragOffsetX, dragOffsetY, isDragging = false;
function initCanvas(){
canvas = document.getElementById('editorCanvas');
if(!canvas) return;
ctx = canvas.getContext('2d');
img = new Image();
textObjects = [];
redrawCanvas();
canvas.onmousedown = onMouseDown;
window.onmousemove = onMouseMove;
window.onmouseup = onMouseUp;
}
function redrawCanvas(){
if(!ctx) return;
ctx.clearRect(0,0,canvas.width,canvas.height);
if(img.src){
const scale = Math.min(canvas.width/img.width, canvas.height/img.height);
const x = (canvas.width - img.width*scale)/2;
const y = (canvas.height - img.height*scale)/2;
ctx.drawImage(img, x, y, img.width*scale, img.height*scale);
} else {
ctx.fillStyle = '#1e2a3a';
ctx.fillRect(0,0,canvas.width,canvas.height);
}
textObjects.forEach(txt=>{
ctx.font = `${txt.size}px ${txt.font}`;
ctx.fillStyle = txt.color;
ctx.fillText(txt.text, txt.x, txt.y);
});
}
function getTextIndexAt(x,y){
for(let i=textObjects.length-1;i>=0;i--){
const txt = textObjects[i];
ctx.font = `${txt.size}px ${txt.font}`;
const metrics = ctx.measureText(txt.text);
const width = metrics.width;
const height = txt.size;
if(x>=txt.x-width/2 && x<=txt.x+width/2 && y>=txt.y-height/2 && y<=txt.y+height/2) return i;
}
return -1;
}
function onMouseDown(e){
const rect = canvas.getBoundingClientRect();
const scaleX = canvas.width/rect.width;
const scaleY = canvas.height/rect.height;
const mouseX = (e.clientX - rect.left)*scaleX;
const mouseY = (e.clientY - rect.top)*scaleY;
const idx = getTextIndexAt(mouseX,mouseY);
if(idx!==-1){
currentDragIndex = idx;
dragOffsetX = mouseX - textObjects[idx].x;
dragOffsetY = mouseY - textObjects[idx].y;
isDragging = true;
e.preventDefault();
}
}
function onMouseMove(e){
if(!isDragging || currentDragIndex===-1) return;
const rect = canvas.getBoundingClientRect();
const scaleX = canvas.width/rect.width;
const scaleY = canvas.height/rect.height;
const mouseX = (e.clientX - rect.left)*scaleX;
const mouseY = (e.clientY - rect.top)*scaleY;
textObjects[currentDragIndex].x = mouseX - dragOffsetX;
textObjects[currentDragIndex].y = mouseY - dragOffsetY;
redrawCanvas();
}
function onMouseUp(){
isDragging = false;
currentDragIndex = -1;
}
document.getElementById('uploadImage').onchange = (e)=>{
const file = e.target.files[0];
if(file){
const reader = new FileReader();
reader.onload = (ev)=>{
img = new Image();
img.onload = ()=>{
canvas.width = img.width;
canvas.height = img.height;
redrawCanvas();
};
img.src = ev.target.result;
};
reader.readAsDataURL(file);
}
};
document.getElementById('addTextBtn').onclick = ()=>{
const text = document.getElementById('editText').value.trim();
if(!text) return;
const color = document.getElementById('textColor').value;
const size = parseInt(document.getElementById('textSize').value);
const font = document.getElementById('fontFamily').value;
textObjects.push({text, x: canvas.width/2, y: canvas.height/2, color, size, font});
redrawCanvas();
document.getElementById('editText').value = '';
};
document.getElementById('downloadEditedBtn').onclick = ()=>{
if(!img.src){ alert("Primero sube una imagen"); return; }
const link = document.createElement('a');
link.download = 'panda_edit.png';
link.href = canvas.toDataURL();
link.click();
};
</script>
</body>
</html>
"""

# ============================================
# ENDPOINTS
# ============================================
@app.get("/")
async def root(user: dict = Depends(get_current_user)):
    return HTMLResponse(HTML_GENERATOR if user else HTML_LOGIN)

@app.get("/login")
async def login_page():
    return HTMLResponse(HTML_LOGIN)

@app.get("/register")
async def register_page():
    return HTMLResponse(HTML_REGISTER)

@app.post("/register")
async def register_user(username: str = Form(...), email: str = Form(...), password: str = Form(...)):
    with get_db() as conn:
        existing = conn.execute("SELECT id FROM users WHERE username = ? OR email = ?", (username, email)).fetchone()
        if existing:
            return HTMLResponse("<div style='background:#1a1f2e; color:#e94560; padding:2rem; text-align:center; border-radius:1rem;'>❌ Usuario o email ya existe. <a href='/register'>Volver</a></div>", status_code=400)
        hashed = get_password_hash(password)
        conn.execute("INSERT INTO users (username, email, hashed_password) VALUES (?, ?, ?)", (username, email, hashed))
        conn.commit()
    return RedirectResponse("/login", status_code=303)

@app.post("/login")
async def login_user(username: str = Form(...), password: str = Form(...)):
    user = authenticate_user(username, password)
    if not user:
        return HTMLResponse("<div style='background:#1a1f2e; color:#e94560; padding:2rem; text-align:center; border-radius:1rem;'>❌ Credenciales incorrectas. <a href='/login'>Volver</a></div>", status_code=401)
    token = create_access_token(data={"sub": user["username"]})
    response = RedirectResponse("/", status_code=303)
    response.set_cookie(key="token", value=token, httponly=True, max_age=ACCESS_TOKEN_EXPIRE_MINUTES*60)
    return response

@app.get("/logout")
async def logout():
    response = RedirectResponse("/login")
    response.delete_cookie("token")
    return response

# ============================================
# GENERACIÓN (Pollinations.ai con todos los parámetros)
# ============================================
class GenerateRequest(BaseModel):
    prompt: str
    negative_prompt: str = ""
    width: int = 1024
    height: int = 1024
    model: str = "flux"
    steps: int = 30
    guidance: float = 7.5
    seed: int = None

@app.post("/generar")
async def generar(request: GenerateRequest, user: dict = Depends(get_current_user)):
    if not user:
        raise HTTPException(status_code=401, detail="Debes iniciar sesión")
    try:
        base_url = "https://image.pollinations.ai/prompt/"
        encoded_prompt = urllib.parse.quote(request.prompt)
        url = f"{base_url}{encoded_prompt}"
        params = {
            "width": request.width,
            "height": request.height,
            "model": request.model,
            "steps": request.steps,
            "guidance": request.guidance,
        }
        if request.negative_prompt:
            params["negative_prompt"] = request.negative_prompt
        if request.seed:
            params["seed"] = request.seed
        query = urllib.parse.urlencode(params)
        full_url = f"{url}?{query}"
        resp = requests.get(full_url, timeout=90)
        if resp.status_code != 200:
            raise Exception(f"HTTP {resp.status_code}")
        filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}.png"
        path = os.path.join("generated_web", filename)
        with open(path, "wb") as f:
            f.write(resp.content)
        img = Image.open(path)
        img_wm = add_watermark(img)
        img_wm.save(path)
        return {"imagen_url": f"/static/{filename}"}
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

# ============================================
# EJECUCIÓN
# ============================================
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)