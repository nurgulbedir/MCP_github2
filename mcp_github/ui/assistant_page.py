# ui/assistant_page.py

import streamlit as st
import requests
import json
from typing import List, Dict, Any

# HANGİ MODU KULLANACAĞINIZI BURADAN SEÇİN:
# Stabil mod için:
API_URL = "http://127.0.0.1:8000/api/query"
# Canlı akış modu için (backend'de /stream endpoint'i olmalı):
# API_URL = "http://127.0.0.1:8000/api/stream"

USE_STREAMING = "/stream" in API_URL


def app():
    # --- Ana menüye dönmek için buton ---
    if st.button("🏠 Ana Menüye Dön"):
        st.session_state.page = 'home'
        # Sayfa değiştirirken sohbet geçmişini temizlemek iyi bir pratiktir
        if 'messages' in st.session_state:
            del st.session_state['messages']
        st.rerun()

    st.title(f"🚀 AI Asistanı {'(Canlı Akış)' if USE_STREAMING else '(Stabil Mod)'}")
    st.caption("GitHub API'si hakkında sorular sorun veya benden yeni araçlar yaratmamı isteyin.")

    # Oturum hafızasını (session state) başlat
    if "messages" not in st.session_state:
        st.session_state.messages = [{"role": "assistant", "content": "Merhaba! Nasıl yardımcı olabilirim?"}]

    # Sohbet geçmişini ekrana yazdır
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    # Kullanıcıdan yeni bir girdi al
    if prompt := st.chat_input("Mesajınızı buraya yazın..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            message_placeholder = st.empty()
            message_placeholder.markdown("Düşünüyorum...")

            try:
                # Sohbet geçmişini backend'in beklediği formata çevir
                cohere_chat_history: List[Dict[str, Any]] = []
                for msg in st.session_state.messages[:-1]:
                    role = "USER" if msg["role"] == "user" else "CHATBOT"
                    cohere_chat_history.append({"role": role, "message": msg["content"]})

                payload = {"message": prompt, "chat_history": cohere_chat_history}

                if USE_STREAMING:
                    # --- Canlı Akış Mantığı ---
                    def stream_generator():
                        with requests.post(API_URL, json=payload, stream=True, timeout=60) as response:
                            response.raise_for_status()
                            for chunk in response.iter_content(chunk_size=None, decode_unicode=True):
                                yield chunk

                    full_response = st.write_stream(stream_generator)
                else:
                    # --- Stabil Mod Mantığı ---
                    response = requests.post(API_URL, json=payload, timeout=60)
                    response.raise_for_status()

                    if not response.text:
                        full_response = "Üzgünüm, AI servisinden boş bir yanıt alındı. Lütfen tekrar deneyin."
                        message_placeholder.error(full_response)
                    else:
                        api_response = response.json()
                        full_response = api_response.get("reply", "Bir hata oluştu ve cevap alınamadı.")
                        message_placeholder.markdown(full_response)

                st.session_state.messages.append({"role": "assistant", "content": full_response})

            except requests.exceptions.Timeout:
                error_message = "API'den yanıt beklenenden uzun sürdü. Sunucu meşgul olabilir. Lütfen tekrar deneyin."
                message_placeholder.error(error_message)
                st.session_state.messages.append({"role": "assistant", "content": error_message})
            except requests.exceptions.ConnectionError:
                error_message = "API sunucusuna bağlanılamıyor. Backend'in çalıştığından emin misiniz?"
                message_placeholder.error(error_message)
                st.session_state.messages.append({"role": "assistant", "content": error_message})
            except requests.exceptions.RequestException as e:
                try:
                    error_detail = e.response.json().get("detail", str(e))
                except (AttributeError, json.JSONDecodeError):
                    error_detail = f"Sunucudan geçersiz bir yanıt alındı. Backend'i kontrol edin. (Hata: {e})"
                error_message = f"API hatası: {error_detail}"
                message_placeholder.error(error_message)
                st.session_state.messages.append({"role": "assistant", "content": error_message})