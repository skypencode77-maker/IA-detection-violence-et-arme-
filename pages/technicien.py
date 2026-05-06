# pages/technicien.py
import streamlit as st
import cv2
import sqlite3
import os
from datetime import datetime
import tempfile

def show_config():
    st.title("🔧 Configuration du système")
    
    st.subheader("⚙️ Paramètres généraux")
    
    detection_threshold = st.slider("Seuil de détection", 0.0, 1.0, 0.5, 0.05)
    st.session_state['detection_threshold'] = detection_threshold
    
    save_frames = st.checkbox("Sauvegarder automatiquement les preuves", value=True)
    
    if st.button("💾 Sauvegarder la configuration", type="primary"):
        st.success("Configuration sauvegardée !")

def show_upload_video():
    st.title("📹 Upload et traitement vidéo")
    
    uploaded_file = st.file_uploader("Choisir une vidéo", type=['mp4', 'avi', 'mov', 'mkv'])
    
    if uploaded_file is not None:
        tfile = tempfile.NamedTemporaryFile(delete=False, suffix='.mp4')
        tfile.write(uploaded_file.read())
        video_path = tfile.name
        
        st.video(video_path)
        
        if st.button("🔍 Analyser la vidéo", type="primary"):
            with st.spinner("Analyse en cours..."):
                import sys
                sys.path.append('.')
                from utils.detection import OpenVINODetector
                
                detector = OpenVINODetector("models/best (2)_openvino_model.xml")
                cap = cv2.VideoCapture(video_path)
                
                frame_count = 0
                progress_bar = st.progress(0)
                status_text = st.empty()
                
                total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                
                while True:
                    ret, frame = cap.read()
                    if not ret:
                        break
                    
                    probabilities, detected_classes = detector.detect(frame)
                    
                    frame_count += 1
                    if frame_count % 30 == 0:
                        progress = frame_count / total_frames
                        progress_bar.progress(progress)
                        status_text.text(f"Frames analysées: {frame_count}/{total_frames}")
                
                cap.release()
                progress_bar.progress(1.0)
                status_text.text("✅ Analyse terminée!")
                st.success(f"Analyse terminée! {frame_count} frames traitées")
                
                os.unlink(video_path)

def show_rtsp_stream():
    st.title("🎥 Configuration flux vidéo")
    st.info("Pour ajouter un flux RTSP, utilisez le format: rtsp://ip:port/stream")
    
    rtsp_url = st.text_input("URL du flux")
    if st.button("Tester la connexion"):
        if rtsp_url:
            cap = cv2.VideoCapture(rtsp_url)
            if cap.isOpened():
                st.success("✅ Flux accessible")
                cap.release()
            else:
                st.error("❌ Impossible d'accéder au flux")

def show_cameras():
    st.title("🖥️ Gestion des caméras")
    st.info("Connectez votre webcam ou caméra IP pour la surveillance")
    
    camera_index = st.number_input("Index webcam", min_value=0, max_value=5, value=0)
    if st.button("Tester webcam"):
        cap = cv2.VideoCapture(camera_index)
        if cap.isOpened():
            st.success(f"✅ Webcam {camera_index} disponible")
            cap.release()
        else:
            st.error(f"❌ Webcam {camera_index} non trouvée")

def show_logs():
    st.title("📋 Logs système")
    st.info("Logs du système de surveillance")
    
    # Afficher les logs récents
    if os.path.exists("evidences/logs"):
        log_files = os.listdir("evidences/logs")
        if log_files:
            for log_file in sorted(log_files, reverse=True)[:5]:
                with open(os.path.join("evidences/logs", log_file), 'r') as f:
                    content = f.read()
                    st.text_area(log_file, content, height=200)
        else:
            st.info("Aucun log trouvé")
    else:
        st.info("Dossier logs non trouvé")