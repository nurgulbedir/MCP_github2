
from creator.api_parser import OpenAPIParser
from creator.api_client import APIClient
from creator.tool_manager import tool_manager
import asyncio
from typing import Dict, Any, Callable


# Bu dosya, orkestratörün çağırdığı 'create_tool_from_swagger' aracını içerir.
# Bu araç, yeni modüler sınıfları (Parser, Client, Manager) kullanarak çalışır.

async def create_tool_from_swagger(swagger_url: str, endpoint_path: str, http_method: str) -> str:
    """
    Yeni modüler yapıyı kullanarak bir Swagger URL'sinden araç oluşturur,
    hafızaya kaydeder ve kullanıcıya bir sonuç mesajı döndürür.
    """
    try:
        # --- DÜZELTME BAŞLANGICI ---
        # 1. Adım: Parser'ı BOŞ olarak başlat.
        parser = OpenAPIParser()

        # 2. Adım: 'load_spec' metodunu çağırarak URL'yi yükle.
        # Bu senkron bir işlem olduğu için, asenkron bir fonksiyonda
        # 'to_thread' ile çalıştırmak en iyi pratiktir ve sunucunun tıkanmasını önler.
        await asyncio.to_thread(parser.load_spec, swagger_url)

        # 3. Adım: Tüm endpoint'leri ayrıştır.
        all_endpoints = await asyncio.to_thread(parser.parse_endpoints)
        # --- DÜZELTME SONU ---

        # Doğru endpoint'i, yol ve metot kombinasyonuna göre bul
        target_endpoint_id = None
        target_endpoint_details = None
        for endpoint_id, details in all_endpoints.items():
            if details['path'] == endpoint_path and details['method'].lower() == http_method.lower():
                target_endpoint_id = endpoint_id
                target_endpoint_details = details
                break

        if not target_endpoint_details:
            return f"Hata: '{http_method.upper()} {endpoint_path}' yolu Swagger dosyasında bulunamadı."

        # Dinamik bir 'client' ve 'tool' fonksiyonu oluştur
        api_client = APIClient(base_url=parser.base_url)

        # Bu, LLM tarafından çağrılacak olan asıl araç fonksiyonu olacak
        async def dynamic_tool(**kwargs):
            params_for_client = {
                "path": {k: v for k, v in kwargs.items() if k in target_endpoint_details.get("path_params", {})},
                "query": {k: v for k, v in kwargs.items() if k in target_endpoint_details.get("query_params", {})},
                "body": kwargs.get("data")
            }
            return await asyncio.to_thread(api_client.execute_request, target_endpoint_details, params_for_client)

        # Aracın LLM tanımını oluştur
        param_defs = {}
        all_params = {**target_endpoint_details.get("path_params", {}),
                      **target_endpoint_details.get("query_params", {})}
        for name, info in all_params.items():
            param_defs[name] = {"description": info.get("description", f"{name} için bir değer"), "type": "string",
                                "required": info.get("required", False)}
        if target_endpoint_details.get("request_body"):
            param_defs["data"] = {"description": "İsteğin gövdesi (JSON formatında)", "type": "string",
                                  "required": True}

        tool_name = target_endpoint_id.replace("/", "_").replace("-", "_").replace("{", "").replace("}", "")
        tool_definition = {
            "name": tool_name,
            "description": target_endpoint_details.get("summary", "Dinamik olarak oluşturulmuş araç."),
            "parameter_definitions": param_defs
        }

        # Aracı ve Tanımını Hafızaya Kaydet
        tool_manager.register_tool(tool_name, dynamic_tool, tool_definition)

        return f"'{tool_name}' aracı başarıyla oluşturuldu ve artık kullanılabilir."

    except Exception as e:
        # Hata ayıklama için daha detaylı log
        print(f"!!! CREATE TOOL HATASI: {type(e).__name__} - {e} !!!")
        return f"Araç oluşturulurken bir hata oluştu: {e}"