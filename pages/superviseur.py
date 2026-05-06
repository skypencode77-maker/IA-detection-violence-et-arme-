# pages/superviseur.py
import streamlit as st
import cv2
import numpy as np
from datetime import datetime
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd
import sqlite3
import os
from PIL import Image
import time
import tempfile

# Import des modules personnalisés
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.detection import OpenVINODetector
from utils.alerte import get_alerte, envoyer_alerte

# Initialisation du détecteur
@st.cache_resource
def init_detector():
    model_path = os.path.join("models", "best (2)_openvino_model.xml")
    if not os.path.exists(model_path):
        st.error(f"❌ Modèle non trouvé: {model_path}")
        st.info("Veuillez copier votre modèle OpenVINO dans le dossier 'models'")
        return None
    return OpenVINODetector(model_path)

def save_alert_to_db(alerte, classes, photo_path, video_path):
    conn = sqlite3.connect('surveillance.db')
    c = conn.cursor()
    c.execute("""INSERT INTO alerts (timestamp, niveau, message, classes, photo_path, video_path, status)
                 VALUES (?, ?, ?, ?, ?, ?, ?)""",
              (datetime.now().isoformat(), alerte['niveau'], alerte['message'], 
               str(classes), photo_path, video_path, 'non_lu'))
    conn.commit()
    conn.close()

def show_dashboard():
    st.title("🏠 Tableau de bord Superviseur")
    
    # Statistiques rapides
    conn = sqlite3.connect('surveillance.db')
    
    # Nombre d'alertes aujourd'hui
    today = datetime.now().strftime("%Y-%m-%d")
    alerts_today = pd.read_sql_query(f"SELECT COUNT(*) FROM alerts WHERE timestamp LIKE '{today}%'", conn)
    
    # Alertes non lues
    unread = pd.read_sql_query("SELECT COUNT(*) FROM alerts WHERE status='non_lu'", conn)
    
    # Dernières alertes
    last_alerts = pd.read_sql_query("SELECT * FROM alerts ORDER BY timestamp DESC LIMIT 5", conn)
    
    # Nombre de photos
    photos_count = 0
    if os.path.exists("evidences/photos"):
        photos_count = len([f for f in os.listdir("evidences/photos") if f.endswith(('.jpg', '.png', '.jpeg'))])
    
    conn.close()
    
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("🚨 Alertes aujourd'hui", alerts_today.iloc[0, 0] if not alerts_today.empty else 0)
    with col2:
        st.metric("📋 Alertes non lues", unread.iloc[0, 0] if not unread.empty else 0)
    with col3:
        st.metric("🎥 Caméras actives", "1")
    with col4:
        st.metric("💾 Preuves stockées", photos_count)
    
    st.markdown("---")
    
    # Graphique des alertes
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("📊 Évolution des alertes")
        if not last_alerts.empty:
            last_alerts['date'] = pd.to_datetime(last_alerts['timestamp']).dt.date
            daily_counts = last_alerts.groupby('date').size().reset_index(name='count')
            fig = px.line(daily_counts, x='date', y='count', title="Alertes par jour")
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Aucune donnée d'alerte")
    
    with col2:
        st.subheader("🥧 Répartition des alertes")
        if not last_alerts.empty:
            type_counts = last_alerts['niveau'].value_counts()
            fig = px.pie(values=type_counts.values, names=type_counts.index, title="Type d'alertes")
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Aucune donnée disponible")
    
    # Dernières alertes
    st.subheader("🕒 Dernières alertes")
    if not last_alerts.empty:
        for _, alert in last_alerts.iterrows():
            col1, col2, col3 = st.columns([2, 3, 1])
            with col1:
                niveau_color = {
                    'URGENCE': '🔴',
                    'CRITIQUE': '🟠',
                    'ELEVE': '🔵',
                    'MODERE': '🟡'
                }.get(alert['niveau'], '⚪')
                st.write(f"{niveau_color} **{alert['niveau']}**")
            with col2:
                msg = alert['message'][:50] + "..." if len(alert['message']) > 50 else alert['message']
                st.write(msg)
            with col3:
                st.write(alert['timestamp'][:16])
    else:
        st.info("Aucune alerte pour le moment")

def show_live_cameras():
    st.title("📹 Caméras en direct")
    
    # CSS pour le cadre vidéo
    st.markdown("""
    <style>
    .video-frame {
        border: 3px solid #00ff00;
        border-radius: 15px;
        background-color: #000;
        box-shadow: 0 4px 20px rgba(0,0,0,0.5);
        overflow: hidden;
        margin: 0 auto;
    }
    .video-title {
        text-align: center;
        font-weight: bold;
        margin-bottom: 15px;
        color: white;
        background: linear-gradient(90deg, #667eea, #764ba2);
        padding: 10px;
        border-radius: 10px;
    }
    .status-bar {
        background: #1e1e1e;
        padding: 10px;
        border-radius: 10px;
        margin-top: 10px;
    }
    </style>
    """, unsafe_allow_html=True)
    
    # Paramètres du cadre
    col_size1, col_size2, col_size3 = st.columns(3)
    with col_size1:
        frame_width = st.selectbox("📐 Largeur du cadre", [640, 800, 1024, 1280], index=1)
    with col_size2:
        frame_height = st.selectbox("📏 Hauteur du cadre", [480, 600, 768, 720], index=1)
    with col_size3:
        show_detection = st.checkbox("🎯 Afficher détections", value=True)
    
    # Sélection de la source
    source_type = st.radio(
        "📡 Type de source",
        ["📷 Webcam", "🎥 Fichier vidéo"],
        horizontal=True
    )
    
    video_source = None
    
    if source_type == "📷 Webcam":
        camera_index = st.number_input("🎥 Index webcam", min_value=0, max_value=5, value=0)
        video_source = camera_index
        
    elif source_type == "🎥 Fichier vidéo":
        uploaded_file = st.file_uploader("📂 Charger une vidéo", type=['mp4', 'avi', 'mov', 'mkv'])
        if uploaded_file:
            tfile = tempfile.NamedTemporaryFile(delete=False, suffix='.mp4')
            tfile.write(uploaded_file.read())
            video_source = tfile.name
    
    st.markdown("---")
    
    # Options supplémentaires
    col1, col2 = st.columns(2)
    with col1:
        save_evidence = st.checkbox("💾 Sauvegarder preuves", value=True)
    with col2:
        alert_threshold = st.slider("🎯 Seuil de confiance", 0.0, 1.0, 0.5, 0.05)
        st.session_state['detection_threshold'] = alert_threshold
    
    if video_source is not None:
        if st.button("▶️ Démarrer la surveillance", type="primary", use_container_width=True):
            
            # Titre du cadre
            st.markdown(f'<div class="video-title">🎥 FLUX VIDEO EN DIRECT</div>', unsafe_allow_html=True)
            
            # Créer le cadre avec la taille choisie et y mettre la vidéo DIRECTEMENT
            with st.container():
                # Afficher le cadre avec l'image à l'intérieur
                frame_placeholder = st.empty()
                
                # Ajouter une bordure autour du placeholder
                st.markdown(f"""
                <div style="
                    width: {frame_width}px;
                    margin: 0 auto;
                    padding: 5px;
                    background: #000;
                    border: 3px solid #00ff00;
                    border-radius: 10px;
                ">
                </div>
                """, unsafe_allow_html=True)
            
            # Barre d'état
            status_container = st.container()
            with status_container:
                st.markdown('<div class="status-bar">', unsafe_allow_html=True)
                col_status1, col_status2, col_status3, col_status4 = st.columns(4)
                fps_placeholder = col_status1.empty()
                detection_count_placeholder = col_status2.empty()
                alert_count_placeholder = col_status3.empty()
                status_icon_placeholder = col_status4.empty()
                st.markdown('</div>', unsafe_allow_html=True)
            
            alert_placeholder = st.empty()
            
            detector = init_detector()
            if detector is None:
                st.error("❌ Modèle non chargé")
                return
            
            cap = cv2.VideoCapture(video_source)
            
            if not cap.isOpened():
                st.error("❌ Impossible d'ouvrir la source vidéo")
                return
            
            frame_count = 0
            alert_frames = []
            last_alert_time = 0
            alert_cooldown = 5
            alert_counter = 0
            start_time = time.time()
            
            st.success("✅ Surveillance active - Appuyez sur Stop pour arrêter")
            
            # Bouton stop centré
            col_btn1, col_btn2, col_btn3 = st.columns([1, 2, 1])
            with col_btn2:
                stop_button = st.button("⏹️ Arrêter la surveillance", type="primary", use_container_width=True)
            
            while not stop_button:
                ret, frame = cap.read()
                if not ret:
                    if source_type == "🎥 Fichier vidéo":
                        st.warning("🏁 Fin de la vidéo")
                        break
                    else:
                        st.error("❌ Perte de connexion à la caméra")
                        break
                
                # Détection YOLO
                boxes, scores, class_ids = detector.detect(frame)
                
                # Classes uniques détectées
                detected_classes = list(set(class_ids))
                
                # Afficher les résultats
                if show_detection:
                    frame_annotated = detector.draw_results(frame, boxes, scores, class_ids)
                else:
                    frame_annotated = frame
                
                # Redimensionner l'image à la taille du cadre
                frame_resized = cv2.resize(frame_annotated, (frame_width, frame_height))
                
                # Convertir BGR vers RGB
                frame_rgb = cv2.cvtColor(frame_resized, cv2.COLOR_BGR2RGB)
                
                # Afficher l'image DANS le cadre (remplace le contenu du placeholder)
                frame_placeholder.image(frame_rgb, channels="RGB", use_container_width=False, width=frame_width)
                
                # Mettre à jour les statistiques
                frame_count += 1
                elapsed_time = time.time() - start_time
                fps = frame_count / elapsed_time if elapsed_time > 0 else 0
                
                fps_placeholder.metric("📊 FPS", f"{fps:.1f}")
                detection_count_placeholder.metric("🎯 Détections", len(detected_classes))
                alert_count_placeholder.metric("🚨 Alertes", alert_counter)
                
                if detected_classes:
                    status_icon_placeholder.error("🔴 ALERTE ACTIVE")
                else:
                    status_icon_placeholder.success("🟢 SURVEILLANCE")
                
                # Sauvegarder les preuves en cas d'alerte
                if detected_classes and save_evidence:
                    alerte = get_alerte(detected_classes)
                    current_time = time.time()
                    
                    if current_time - last_alert_time > alert_cooldown and alerte['priorite'] >= 2:
                        last_alert_time = current_time
                        alert_counter += 1
                        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
                        
                        os.makedirs("evidences/photos", exist_ok=True)
                        photo_path = f"evidences/photos/alerte_{timestamp}.jpg"
                        cv2.imwrite(photo_path, frame)
                        
                        alert_frames.append(frame)
                        if len(alert_frames) >= 16:
                            os.makedirs("evidences/videos", exist_ok=True)
                            video_path = f"evidences/videos/sequence_{timestamp}.mp4"
                            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
                            h, w = frame.shape[:2]
                            out = cv2.VideoWriter(video_path, fourcc, 15.0, (w, h))
                            for f in alert_frames[-16:]:
                                out.write(f)
                            out.release()
                            save_alert_to_db(alerte, detected_classes, photo_path, video_path)
                            alert_placeholder.error(f"🚨 {alerte['message']}")
                        else:
                            save_alert_to_db(alerte, detected_classes, photo_path, None)
                            alert_placeholder.warning(f"⚠️ {alerte['message']}")
                
                # Mettre à jour le statut des détections
                if detected_classes:
                    classes_names = [detector.classes.get(c, f"Classe_{c}") for c in detected_classes]
                    alert_placeholder.info(f"🔍 Détections: {', '.join(classes_names)}")
                else:
                    if alert_counter == 0:
                        alert_placeholder.info("🔍 Surveillance active - Aucune menace détectée")
                
                # Petit délai pour contrôler le FPS
                time.sleep(0.033)
            
            cap.release()
            st.info("🛑 Surveillance arrêtée")
    else:
        st.info("👈 Sélectionnez une source vidéo et cliquez sur Démarrer")
def show_alerts():
    st.title("🚨 Gestion des alertes")
    
    col1, col2, col3 = st.columns(3)
    with col1:
        niveau_filter = st.selectbox("Niveau d'alerte", ["Tous", "URGENCE", "CRITIQUE", "ELEVE", "MODERE"])
    with col2:
        date_filter = st.date_input("Date", value=None)
    with col3:
        status_filter = st.selectbox("Statut", ["Tous", "non_lu", "lu", "traité"])
    
    conn = sqlite3.connect('surveillance.db')
    query = "SELECT * FROM alerts"
    conditions = []
    params = []
    
    if niveau_filter != "Tous":
        conditions.append("niveau=?")
        params.append(niveau_filter)
    if date_filter:
        conditions.append("timestamp LIKE ?")
        params.append(f"{date_filter}%")
    if status_filter != "Tous":
        conditions.append("status=?")
        params.append(status_filter)
    
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    
    query += " ORDER BY timestamp DESC"
    
    alerts = pd.read_sql_query(query, conn, params=params)
    conn.close()
    
    if not alerts.empty:
        for idx, alert in alerts.iterrows():
            with st.expander(f"🚨 {alert['message']} - {alert['timestamp']}"):
                col1, col2 = st.columns(2)
                
                with col1:
                    st.markdown(f"**Niveau:** {alert['niveau']}")
                    st.markdown(f"**Classes:** {alert['classes']}")
                    st.markdown(f"**Statut:** {alert['status']}")
                    
                    new_status = st.selectbox(
                        "Modifier le statut",
                        ["non_lu", "lu", "traité"],
                        index=["non_lu", "lu", "traité"].index(alert['status']),
                        key=f"status_{alert['id']}"
                    )
                    if new_status != alert['status']:
                        conn = sqlite3.connect('surveillance.db')
                        c = conn.cursor()
                        c.execute("UPDATE alerts SET status=? WHERE id=?", (new_status, alert['id']))
                        conn.commit()
                        conn.close()
                        st.rerun()
                
                with col2:
                    if alert['photo_path'] and os.path.exists(alert['photo_path']):
                        img = Image.open(alert['photo_path'])
                        st.image(img, caption="Photo de l'incident", use_container_width=True)
                        
                        with open(alert['photo_path'], "rb") as file:
                            st.download_button(
                                label="📸 Télécharger la photo",
                                data=file,
                                file_name=f"preuve_{alert['id']}.jpg",
                                mime="image/jpeg",
                                key=f"photo_{alert['id']}"
                            )
                    
                    if alert['video_path'] and os.path.exists(alert['video_path']):
                        st.video(alert['video_path'])
                        with open(alert['video_path'], "rb") as file:
                            st.download_button(
                                label="🎥 Télécharger la vidéo",
                                data=file,
                                file_name=f"video_{alert['id']}.mp4",
                                mime="video/mp4",
                                key=f"video_{alert['id']}"
                            )
    else:
        st.info("📭 Aucune alerte trouvée")

def show_evidences():
    st.title("📸 Preuves et archivage")
    
    tab1, tab2 = st.tabs(["🖼️ Photos", "🎥 Vidéos"])
    
    with tab1:
        st.subheader("Photos des incidents")
        if os.path.exists("evidences/photos"):
            photos = [f for f in os.listdir("evidences/photos") if f.endswith(('.jpg', '.png', '.jpeg'))]
            photos = sorted(photos, reverse=True)
            if photos:
                cols = st.columns(3)
                for idx, photo in enumerate(photos[:9]):
                    with cols[idx % 3]:
                        photo_path = os.path.join("evidences/photos", photo)
                        try:
                            img = Image.open(photo_path)
                            st.image(img, caption=photo[:20], use_container_width=True)
                            with open(photo_path, "rb") as file:
                                st.download_button("📥", file, file_name=photo, key=f"dl_{photo}")
                        except Exception as e:
                            st.error(f"Erreur chargement {photo}: {e}")
            else:
                st.info("Aucune photo disponible")
        else:
            st.info("Dossier photos non trouvé")
    
    with tab2:
        st.subheader("Séquences vidéo")
        if os.path.exists("evidences/videos"):
            videos = [f for f in os.listdir("evidences/videos") if f.endswith(('.mp4', '.avi', '.mov'))]
            videos = sorted(videos, reverse=True)
            if videos:
                for video in videos:
                    video_path = os.path.join("evidences/videos", video)
                    try:
                        st.video(video_path)
                        with open(video_path, "rb") as file:
                            st.download_button(
                                "📥 Télécharger la vidéo", 
                                file, 
                                file_name=video, 
                                key=f"dl_video_{video}"
                            )
                        st.markdown("---")
                    except Exception as e:
                        st.error(f"Erreur chargement {video}: {e}")
            else:
                st.info("Aucune vidéo disponible")
        else:
            st.info("Dossier vidéos non trouvé")

def show_statistics():
    st.title("📊 Statistiques détaillées")
    
    conn = sqlite3.connect('surveillance.db')
    
    stats = pd.read_sql_query("""
        SELECT 
            niveau,
            COUNT(*) as nombre,
            DATE(timestamp) as date
        FROM alerts
        GROUP BY niveau, DATE(timestamp)
        ORDER BY date DESC
    """, conn)
    
    if not stats.empty:
        fig = px.bar(stats, x='date', y='nombre', color='niveau', 
                     title="Alertes par niveau et par jour",
                     barmode='group')
        st.plotly_chart(fig, use_container_width=True)
        
        niveau_counts = stats.groupby('niveau')['nombre'].sum().reset_index()
        fig = px.pie(niveau_counts, values='nombre', names='niveau', title="Répartition par niveau")
        st.plotly_chart(fig, use_container_width=True)
        
        st.subheader("📥 Export des données")
        csv = stats.to_csv(index=False)
        st.download_button(
            "Télécharger les statistiques (CSV)", 
            csv, 
            "statistiques.csv", 
            "text/csv"
        )
    else:
        st.info("Pas assez de données pour générer des statistiques")
    
    conn.close()








    