# ui/dashboard_page.py

import streamlit as st
import requests
import pandas as pd

ANALYZE_API_URL = "http://127.0.0.1:8000/api/analyze_swagger"
CREATE_TOOLS_API_URL = "http://127.0.0.1:8000/api/create_tools_bulk"


def app():
    if st.button("🏠 Ana Menüye Dön"):
        st.session_state.page = 'home'
        if 'grouped_endpoints' in st.session_state: del st.session_state['grouped_endpoints']
        if 'test_results' in st.session_state: del st.session_state['test_results']
        st.rerun()

    st.title("MCP Tool Yaratıcı (Dashboard Modu)")
    st.caption("Bir Swagger/OpenAPI URL'si analiz ederek toplu halde MCP Tool'lar oluşturun.")

    st.subheader("1. Adım: API Tanımını Analiz Et")
    swagger_url = st.text_input(
        "Analiz edilecek Swagger/OpenAPI URL'sini girin:",
        "https://raw.githubusercontent.com/github/rest-api-description/main/descriptions/api.github.com/api.github.com.2022-11-28.json"
    )

    if st.button("🔍 API'yi Analiz Et", type="primary"):
        if swagger_url:
            with st.spinner("Swagger dosyası okunuyor ve endpoint'ler analiz ediliyor..."):
                try:
                    response = requests.post(ANALYZE_API_URL, json={"url": swagger_url}, timeout=60)
                    response.raise_for_status()
                    data = response.json()
                    st.session_state.grouped_endpoints = data.get("grouped_endpoints", {})
                    total_endpoints = sum(len(v) for v in st.session_state.grouped_endpoints.values())
                    st.success(
                        f"Analiz tamamlandı! {total_endpoints} adet endpoint bulundu ve metodlara göre gruplandı.")
                except requests.exceptions.RequestException as e:
                    st.error(f"API Analizi Başarısız: {e}")
        else:
            st.warning("Lütfen analiz için bir URL girin.")

    # --- YENİ GRUPLANMIŞ GÖSTERİM MANTIĞI ---
    if "grouped_endpoints" in st.session_state and st.session_state.grouped_endpoints:
        st.subheader("2. Adım: Araçları Seçin ve Oluşturun")

        # Her bir metot (GET, POST vb.) için ayrı bir bölüm oluştur
        for method, endpoints in st.session_state.grouped_endpoints.items():
            # Metot başlığını ve endpoint sayısını göster
            st.markdown(f"#### {method} Endpoints ({len(endpoints)} adet)")

            df = pd.DataFrame(endpoints)
            # Her grup için ayrı bir data_editor oluştur
            edited_df = st.data_editor(
                df,
                key=f"editor_{method}",  # Her editör için benzersiz bir anahtar (key)
                column_config={"selected": st.column_config.CheckboxColumn("Oluştur?", default=False), "method": None},
                # 'method' sütununu gizle
                disabled=["path", "summary"],
                hide_index=True,
                use_container_width=True
            )
            # Session state'i güncellenmiş veriyle değiştir
            st.session_state.grouped_endpoints[method] = edited_df.to_dict('records')

        if st.button("🛠️ Seçilenleri MCP Tool'a Çevir"):
            # Tüm gruplardaki seçili araçları tek bir listede topla
            all_selected_tools = []
            for endpoint_list in st.session_state.grouped_endpoints.values():
                selected_in_group = [tool for tool in endpoint_list if tool['selected']]
                all_selected_tools.extend(selected_in_group)

            if all_selected_tools:
                with st.spinner(f"{len(all_selected_tools)} adet araç oluşturuluyor..."):
                    # TODO: Backend'e /api/create_tools_bulk isteği atılacak.
                    st.session_state.test_results = f"{len(all_selected_tools)} araç için test sonuçları burada gösterilecek."
                    st.success("Tüm araçlar başarıyla oluşturuldu!")
            else:
                st.warning("Lütfen oluşturmak için en az bir araç seçin.")

    if "test_results" in st.session_state:
        st.subheader("Otomatik Test ve Doğrulama Sonuçları")
        st.code(st.session_state.test_results, language="bash")