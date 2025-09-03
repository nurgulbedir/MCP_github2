# api/endpoints/dashboard.py

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from services.swagger_service import list_all_endpoints
from exceptions.custom_exceptions import CustomAPIException

router = APIRouter()

class AnalyzeRequest(BaseModel):
    url: str

@router.post("/analyze_swagger")
async def handle_analyze_swagger(request: AnalyzeRequest):
    """
    Bir Swagger URL'si alır ve içindeki tüm endpoint'leri
    metotlara göre gruplanmış bir sözlük olarak döndürür.
    """
    try:
        # --- DEĞİŞİKLİK BURADA ---
        endpoints_dict = list_all_endpoints(url=request.url)
        return {"grouped_endpoints": endpoints_dict} # <-- Anahtar adı güncellendi
        # --- DEĞİŞİKLİK SONU ---
    except CustomAPIException as e:
        raise HTTPException(status_code=e.status_code, detail=e.detail)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Swagger analizi sırasında beklenmedik bir hata oluştu: {e}")