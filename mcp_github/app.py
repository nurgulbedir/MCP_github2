# app.py

import streamlit as st
from ui import assistant_page, dashboard_page

# Sayfa konfigürasyonunu ayarla
st.set_page_config(
    page_title="MCP - GitHub AI Otomasyon Platformu",
    page_icon="🤖",
    layout="wide"
)

# Hangi sayfanın gösterileceğini takip etmek için session_state kullan
if 'page' not in st.session_state:
    st.session_state.page = 'home' # Başlangıç sayfası 'home'

# Sayfa yönlendirme mantığı
if st.session_state.page == 'assistant':
    assistant_page.app()
elif st.session_state.page == 'dashboard':
    dashboard_page.app()
else:
    # --- ANA KARŞILAMA EKRANI ---
    st.title("MCP - GitHub AI Otomasyon Platformu")
    st.header("GitHub API'sini Kod Yazmadan Otomatize Edin")
    st.write("---")
    st.subheader("Lütfen kullanmak istediğiniz modu seçin:")

    col1, col2 = st.columns(2)
    with col1:
        st.info("🤖 **AI Asistanı (Sohbet Modu)**")
        st.write("GitHub hakkında doğal dilde sorular sorun, repoları analiz edin veya sizin için anında yeni API araçları yaratmasını talep edin.")
        if st.button("Sohbeti Başlat", use_container_width=True, type="primary"):
            st.session_state.page = 'assistant'
            st.rerun()
    with col2:
        st.info("🛠️ **MCP Tool Yaratıcı (Dashboard)**")
        st.write("Bir Swagger URL'si vererek içindeki tüm API endpoint'lerini listeleyin. İstediklerinizi seçerek saniyeler içinde toplu halde çalıştırılabilir araçlara dönüştürün.")
        if st.button("Dashboard'u Aç", use_container_width=True):
            st.session_state.page = 'dashboard'
            st.rerun()