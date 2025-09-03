# tools/static_tools.py

# Statik araçların asıl fonksiyonlarını içeren dosyaları import et
from .github_tools import list_github_repos, get_github_user_info
from .swagger_tools import summarize_swagger_api
from creator.selector_tools import create_tool_from_swagger

# --- EKSİK OLAN BİRİNCİ FONKSİYON ---
def get_static_tools():
    """
    Sistemdeki tüm statik (elle yazılmış) ve çalıştırılabilir araç fonksiyonlarını
    bir sözlük olarak döndürür.
    """
    return {
        "list_github_repos": list_github_repos,
        "get_github_user_info": get_github_user_info,
        "summarize_swagger_api": summarize_swagger_api,
        "create_tool_from_swagger": create_tool_from_swagger,
    }

# --- HATA MESAJINDA BELİRTİLEN EKSİK FONKSİYON ---
def get_static_definitions():
    """
    Sistemdeki tüm statik araçların, LLM'in anlayacağı formattaki
    tanımlarını bir liste olarak döndürür.
    """
    return [
        {
            "name": "list_github_repos",
            "description": "Bir kullanıcının GitHub repolarını listeler.",
            "parameter_definitions": {
                "username": {"description": "GitHub kullanıcı adı.", "type": "string", "required": True}
            }
        },
        {
            "name": "get_github_user_info",
            "description": "Bir kullanıcının GitHub profil bilgilerini getirir.",
            "parameter_definitions": {
                "username": {"description": "GitHub kullanıcı adı.", "type": "string", "required": True}
            }
        },
        {
            "name": "summarize_swagger_api",
            "description": "Verilen URL'deki Swagger dokümanını analiz eder ve özetler.",
            "parameter_definitions": {
                "url": {"description": "Swagger dokümanının URL'si.", "type": "string", "required": True},
                "keyword": {"description": "Sonuçları filtrelemek için anahtar kelime.", "type": "string", "required": False}
            }
        },
        {
            "name": "create_tool_from_swagger",
            "description": "Bir Swagger endpoint'inden çalıştırılabilir bir araç üretir.",
            "parameter_definitions": {
                "swagger_url": {"description": "Analiz edilecek Swagger/OpenAPI dokümanının URL'si.", "type": "string", "required": True},
                "endpoint_path": {"description": "Araca dönüştürülecek endpoint yolu.", "type": "string", "required": True},
                "http_method": {"description": "Endpoint metodu (örn: get, post).", "type": "string", "required": True}
            }
        }
    ]