# main.py

from fastapi import FastAPI
from api.endpoints import chat, dashboard
from exceptions.custom_exceptions import CustomAPIException
from exceptions.exception_handlers import custom_api_exception_handler, generic_exception_handler

# FastAPI uygulaması başlatılıyor
app = FastAPI(
    title="MCP - AI Otomasyon Platformu",
    description="Cohere AI ve dinamik araçlar kullanan, hem sohbet asistanı hem de otomasyon panosu sunan bir FastAPI sunucusu.",
    version="3.0.0"
)

# --- Genel Hata Yönetimi ---
app.add_exception_handler(CustomAPIException, custom_api_exception_handler)
app.add_exception_handler(Exception, generic_exception_handler)

# --- API Yönlendiricileri ---
# Sohbet Asistanı endpoint'leri
app.include_router(chat.router, prefix="/api", tags=["Sohbet Asistanı"])

# Dashboard araçları endpoint'leri
app.include_router(dashboard.router, prefix="/api", tags=["Dashboard Araçları"])

# --- Ana Sayfa ---
@app.get("/", tags=["Ana Sayfa"])
async def read_root():
    """
    API'nin çalışıp çalışmadığını kontrol etmek için basit bir endpoint.
    Tarayıcıda http://127.0.0.1:8000/ adresine gidildiğinde bu mesaj görünür.
    """
    return {"message": "MCP - AI Otomasyon Platformu API'sine hoş geldiniz! Test için /docs adresine gidin."}

