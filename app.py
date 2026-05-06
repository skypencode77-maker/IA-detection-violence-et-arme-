"""
app.py - Point d'entrée principal du Système de Surveillance Intelligent
Lancement : python app.py
Structure modulaire : les fonctions peuvent être déplacées dans des fichiers séparés
(pages/login.py, pages/dashboard.py, database.py, auth.py, config.py)
"""

import gradio as gr
import hashlib
import sqlite3
from datetime import datetime

# ===========================
# SECTION 1 : CONFIGURATION
# ===========================
DB_NAME = "surveillance.db"

# CSS global (mode sombre professionnel)
CSS = """
body, .gradio-container {
    background-color: #1a1e26 !important;
    font-family: 'Inter', 'Segoe UI', sans-serif;
    color: #e0e0e0;
    margin: 0;
    padding: 0;
}
/* Fond de vidéosurveillance (utilisé uniquement dans le dashboard) */
.surveillance-bg {
    position: fixed;
    top: 0; left: 0;
    width: 100%; height: 100%;
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    grid-template-rows: repeat(4, 1fr);
    gap: 8px;
    padding: 10px;
    box-sizing: border-box;
    z-index: 0;
    opacity: 0.2;
    pointer-events: none;
}
.cam-thumb {
    position: relative;
    border-radius: 8px;
    overflow: hidden;
    background: #0d1117;
    border: 2px solid transparent;
}
.cam-thumb.active {
    border-color: #00b8c4;
    box-shadow: 0 0 15px rgba(0,184,196,0.3);
}
.cam-img { width:100%; height:100%; position:relative; }
.street1 { background: #2a3b4c; }
.store   { background: #3c4a3a; }
.parking { background: #4a4a3c; }
.street2 { background: #2c3e50; }
.hall    { background: #3e3e4a; }
.street3 { background: #2f4050; }
.store2  { background: #405040; }
.crossing{ background: #3a4a5a; }
.parking2{ background: #4a4a3a; }
.hall2   { background: #3a3a4a; }
.street4 { background: #2a4050; }
.store3  { background: #3e5040; }
.bbox {
    position: absolute;
    border: 2px solid #00b8c4;
    border-radius: 3px;
    box-shadow: 0 0 8px rgba(0,184,196,0.5);
    pointer-events: none;
}
.label {
    position: absolute;
    bottom: 5px; left: 5px;
    background: rgba(0,0,0,0.6);
    color: #00b8c4;
    font-size: 0.7rem;
    padding: 2px 6px;
    border-radius: 4px;
}
/* En-tête du dashboard */
.header-area {
    position: relative;
    z-index: 10;
    display: flex;
    align-items: center;
    padding: 1.5rem 2rem;
    gap: 1rem;
}
.header-logo {
    width: 48px; height: 48px;
    background: url('data:image/svg+xml,<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><circle cx="50" cy="40" r="25" fill="none" stroke="white" stroke-width="8"/><circle cx="50" cy="40" r="10" fill="white"/><rect x="25" y="55" width="50" height="20" rx="5" fill="white" opacity="0.9"/></svg>') no-repeat center;
    background-size: contain;
}
.header-text h1 { font-size:1.5rem; color:white; margin:0; }
.header-text p { font-size:0.9rem; color:#9aa0a6; margin:0.2rem 0 0 0; }

/* Formulaire de connexion */
.login-modal-overlay {
    display: flex;
    justify-content: center;
    align-items: center;
    min-height: 80vh;
}
.login-modal {
    background: #2a323e;
    border-radius: 16px;
    padding: 2.5rem 2rem;
    width: 380px;
    box-shadow: 0 20px 40px rgba(0,0,0,0.5);
    text-align: center;
}
.lock-icon { font-size:3rem; color:#f0b90b; margin-bottom:0.5rem; }
.login-title { font-size:1.8rem; font-weight:600; color:white; margin:0 0 1.5rem 0; }
.input-with-icon input {
    width: 100%;
    padding: 0.8rem 0.8rem 0.8rem 2.5rem;
    background: #1e2430;
    border: 1px solid #3a4250;
    border-radius: 8px;
    color: white;
    font-size: 1rem;
    outline: none;
}
.input-with-icon input:focus {
    border-color: #00b8c4;
    box-shadow: 0 0 0 2px rgba(0,184,196,0.2);
}
.btn-login {
    width:100%;
    padding:0.8rem;
    background:#00b8c4;
    border:none;
    border-radius:8px;
    color:white;
    font-size:1rem;
    font-weight:600;
    cursor:pointer;
    display:flex;
    align-items:center;
    justify-content:center;
    gap:0.5rem;
    margin-top:0.5rem;
}
.btn-login:hover { background:#00a0aa; }
.forgot-link { display:block; margin-top:1rem; color:#00b8c4; text-decoration:none; font-size:0.9rem; cursor:pointer; }
.forgot-link:hover { text-decoration:underline; }

/* Barre latérale du dashboard */
.sidebar-right {
    position: relative;
    z-index: 10;
    display: flex;
    flex-direction: column;
    gap: 0.5rem;
    padding: 1rem;
}
.menu-item {
    display: flex;
    align-items: center;
    gap: 0.8rem;
    padding: 0.8rem 1rem;
    border-radius: 8px;
    color: #9aa0a6;
    font-size: 1rem;
    cursor: pointer;
    transition: all 0.2s;
}
.menu-item.active {
    background: rgba(0,184,196,0.15);
    color: white;
}
.menu-item:hover {
    background: rgba(255,255,255,0.08);
    color: white;
}

/* Tableau des identifiants (page login) */
.test-credentials-panel {
    margin-top: 2rem;
    background: #2a323e;
    border-radius: 12px;
    padding: 1.2rem;
    width: 300px;
    margin-left: auto;
    margin-right: auto;
}
.panel-title { font-size:0.95rem; color:#9aa0a6; margin-bottom:0.8rem; }
.cred-table { width:100%; border-collapse:collapse; font-size:0.85rem; }
.cred-table th { text-align:left; color:#6b7280; padding:0.3rem 0.2rem; }
.cred-table td { color:#e0e0e0; padding:0.3rem 0.2rem; border-bottom:1px solid #3a4250; }

/* Pied de page */
.footer {
    text-align: center;
    color: #4a5560;
    font-size: 0.8rem;
    margin-top: 2rem;
}
"""

# ===========================
# SECTION 2 : BASE DE DONNÉES
# ===========================
def init_db():
    """Crée les tables et insère les utilisateurs de test."""
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (id INTEGER PRIMARY KEY, username TEXT UNIQUE, password TEXT,
                  role TEXT, fullname TEXT, email TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS alerts
                 (id INTEGER PRIMARY KEY, timestamp TEXT, niveau TEXT,
                  message TEXT, classes TEXT, photo_path TEXT, video_path TEXT, status TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS cameras
                 (id INTEGER PRIMARY KEY, name TEXT, source TEXT, type TEXT, status TEXT, last_connection TEXT)''')
    # Utilisateurs de test
    c.execute("INSERT OR IGNORE INTO users VALUES (?,?,?,?,?,?)",
              (1, 'superviseur', hashlib.sha256('admin123'.encode()).hexdigest(),
               'superviseur', 'Admin Superviseur', 'admin@surveillance.com'))
    c.execute("INSERT OR IGNORE INTO users VALUES (?,?,?,?,?,?)",
              (2, 'technicien', hashlib.sha256('tech123'.encode()).hexdigest(),
               'technicien', 'Jean Tech', 'tech@surveillance.com'))
    conn.commit()
    conn.close()

# ===========================
# SECTION 3 : AUTHENTIFICATION
# ===========================
def authenticate(username, password):
    """Vérifie les identifiants et retourne l'utilisateur ou None."""
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    hashed = hashlib.sha256(password.encode()).hexdigest()
    c.execute("SELECT * FROM users WHERE username=? AND password=?", (username, hashed))
    user = c.fetchone()
    conn.close()
    return user

# ===========================
# SECTION 4 : PAGES GRADIO
# ===========================

# 4.1 Page de connexion (avant authentification)
def build_login_page():
    """Renvoie un bloc Gradio contenant le formulaire de connexion et les identifiants test."""
    with gr.Column(visible=True) as login_page:
        gr.HTML('<div style="text-align:center; padding-top:2rem;"><div class="lock-icon">🔒</div><div class="login-title" style="color:white;">Connexion</div></div>')
        with gr.Column(elem_classes="login-modal-overlay"):
            with gr.Column(elem_classes="login-modal"):
                username = gr.Textbox(label="Nom d'utilisateur", placeholder="superviseur")
                password = gr.Textbox(label="Mot de passe", type="password", placeholder="••••••••")
                login_btn = gr.Button("🔑 Se connecter", variant="primary")
                login_msg = gr.Markdown()
                gr.HTML('<a class="forgot-link">Mot de passe oublié ?</a>')
        # Tableau des identifiants de test
        gr.HTML("""
        <div class="test-credentials-panel">
          <div class="panel-title">💡 Identifiants de test</div>
          <table class="cred-table">
            <thead><tr><th>Rôle</th><th>Utilisateur</th><th>Mot de passe</th></tr></thead>
            <tbody>
              <tr><td>👤 Superviseur</td><td>superviseur</td><td>admin123</td></tr>
              <tr><td>🔧 Technicien</td><td>technicien</td><td>tech123</td></tr>
            </tbody>
          </table>
        </div>""")
        gr.HTML('<div class="footer">Utiliser via API · Créé avec Gradio · Paramètres</div>')
    return login_page, username, password, login_btn, login_msg

# 4.2 Dashboard (après authentification)
def build_dashboard():
    """Renvoie le bloc principal avec fond de vidéosurveillance, sidebar et contenu."""
    with gr.Column(visible=False) as dashboard_page:
        # Fond de vidéosurveillance (grille 3x4)
        gr.HTML("""
        <div class="surveillance-bg">
          <div class="cam-thumb active"><div class="cam-img street1"><span class="bbox" style="top:20%;left:30%;width:25%;height:30%;"></span><span class="label">Caméra 01</span></div></div>
          <div class="cam-thumb"><div class="cam-img store"><span class="bbox" style="top:10%;left:50%;width:15%;height:20%;"></span><span class="label">Caméra 02</span></div></div>
          <div class="cam-thumb"><div class="cam-img parking"><span class="label">Caméra 03</span></div></div>
          <div class="cam-thumb"><div class="cam-img street2"><span class="bbox" style="top:30%;left:20%;width:30%;height:40%;"></span><span class="label">Caméra 04</span></div></div>
          <div class="cam-thumb"><div class="cam-img hall"><span class="label">Caméra 05</span></div></div>
          <div class="cam-thumb"><div class="cam-img street3"><span class="bbox" style="top:50%;left:40%;width:20%;height:30%;"></span><span class="label">Caméra 06</span></div></div>
          <div class="cam-thumb"><div class="cam-img store2"><span class="label">Caméra 07</span></div></div>
          <div class="cam-thumb"><div class="cam-img crossing"><span class="bbox" style="top:10%;left:10%;width:40%;height:80%;"></span><span class="bbox" style="top:20%;left:60%;width:25%;height:30%;"></span><span class="label">Caméra 08</span></div></div>
          <div class="cam-thumb"><div class="cam-img parking2"><span class="label">Caméra 09</span></div></div>
          <div class="cam-thumb"><div class="cam-img hall2"><span class="label">Caméra 10</span></div></div>
          <div class="cam-thumb"><div class="cam-img street4"><span class="bbox" style="top:30%;left:50%;width:20%;height:25%;"></span><span class="label">Caméra 11</span></div></div>
          <div class="cam-thumb"><div class="cam-img store3"><span class="label">Caméra 12</span></div></div>
        </div>""")
        with gr.Row():
            # Colonne gauche : en-tête + contenu principal
            with gr.Column(scale=5):
                gr.HTML('<div class="header-area"><div class="header-logo"></div><div class="header-text"><h1>Système de Surveillance Intelligent</h1><p>Détection de violence et d\'armes en temps réel</p></div></div>')
                dashboard_content = gr.Markdown("### Bienvenue sur le tableau de bord")
                # Bouton de déconnexion discret
                logout_btn = gr.Button("Se déconnecter", variant="secondary", size="sm")
            # Colonne droite : sidebar
            with gr.Column(scale=2, min_width=220):
                gr.HTML('''<div class="sidebar-right">
                    <div class="menu-item active">🗄️ Dashboard</div>
                    <div class="menu-item">📹 Caméras</div>
                    <div class="menu-item">📅 Événements</div>
                    <div class="menu-item">📄 Rapports</div>
                    <div class="menu-item">👥 Utilisateurs</div>
                    <div class="menu-item">⚙️ Paramètres</div>
                </div>''')
        gr.HTML('<div class="footer">Utiliser via API · Créé avec Gradio · Paramètres</div>')
    return dashboard_page, dashboard_content, logout_btn

# ===========================
# SECTION 5 : LOGIQUE APPLICATIVE
# ===========================
def create_app():
    """Assemble l'interface Gradio et définit les interactions."""
    with gr.Blocks() as app:
        # État de session utilisateur
        user_state = gr.State(None)

        # Construction des deux pages
        login_page, username, password, login_btn, login_msg = build_login_page()
        dashboard_page, dashboard_content, logout_btn = build_dashboard()

        # Callback de connexion
        def handle_login(username, password):
            if not username or not password:
                return None, "❌ Veuillez remplir tous les champs", gr.Column(visible=True), gr.Column(visible=False)
            user = authenticate(username, password)
            if user:
                return user, f"✅ Connecté en tant que {user[4]}", gr.Column(visible=False), gr.Column(visible=True)
            return None, "❌ Identifiants incorrects", gr.Column(visible=True), gr.Column(visible=False)

        # Callback de déconnexion
        def handle_logout():
            return None, gr.Column(visible=True), gr.Column(visible=False)

        # Liaison des événements
        login_btn.click(
            fn=handle_login,
            inputs=[username, password],
            outputs=[user_state, login_msg, login_page, dashboard_page]
        )
        logout_btn.click(
            fn=handle_logout,
            outputs=[user_state, login_page, dashboard_page]
        )

    return app

# ===========================
# SECTION 6 : LANCEMENT
# ===========================
if __name__ == "__main__":
    init_db()
    app = create_app()
    app.launch(server_name="127.0.0.1", server_port=7860, css=CSS)