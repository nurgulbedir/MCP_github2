import httpx
import yaml
import json
from collections import defaultdict
from exceptions.custom_exceptions import ServiceConnectionError


def _parse_swagger_content(content: str) -> dict:
    """Bir metin içeriğini önce JSON, olmazsa YAML olarak ayrıştırmayı dener."""
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        return yaml.safe_load(content)


async def analyze_swagger_url(url: str, keyword: str = None) -> dict:
    # Bu fonksiyonun mantığı list_all_endpoints ile çok benzediği için
    # onu çağırıp sonucunu özetleyebiliriz. Bu, kod tekrarını önler.
    try:
        grouped_endpoints = await list_all_endpoints(url)

        # list_all_endpoints'in sonucundan bir özet oluştur
        summary_data = {
            "api_title": "Başlık Analiz Edilemedi",  # Varsayılan değer
            "total_endpoints_found": 0,
            "method_counts": defaultdict(int),
            "endpoint_examples": []
        }

        total_count = 0
        for method, endpoints in grouped_endpoints.items():
            summary_data["method_counts"][method] += len(endpoints)
            total_count += len(endpoints)

            for endpoint in endpoints:
                # Eğer anahtar kelime varsa ve eşleşmiyorsa atla
                if keyword and keyword.lower() not in endpoint['path'].lower():
                    continue

                if len(summary_data["endpoint_examples"]) < 4:
                    summary = endpoint.get("summary", "Açıklama yok.")
                    summary_data["endpoint_examples"].append(f"Örn: {method} {endpoint['path']} ({summary})")

        summary_data["total_endpoints_found"] = total_count
        # Başlığı almak için ayrı bir istek gerekebilir, şimdilik bunu atlayalım.
        return summary_data

    except Exception as e:
        raise ServiceConnectionError(service_name=f"Swagger URL ({url})", original_error=str(e))


async def list_all_endpoints(url: str) -> dict:
    """
    Verilen bir Swagger/OpenAPI (v2 & v3) URL'sindeki TÜM endpoint'leri
    gruplanmış bir sözlük olarak döndürür.
    """
    try:
        async with httpx.AsyncClient(follow_redirects=True) as client:
            response = await client.get(url, timeout=90)
        response.raise_for_status()
        content = response.text

        spec_data = _parse_swagger_content(content)

        grouped_endpoints = defaultdict(list)
        paths = spec_data.get("paths", {})

        if not paths:
            return {}

        for path, methods in paths.items():
            # Swagger 2.0'da bazen 'parameters' yol seviyesinde olabilir.
            path_level_params = methods.pop('parameters', [])

            for method, details in methods.items():
                if not isinstance(details, dict): continue  # Geçersiz metod tanımını atla

                # Hem operasyon seviyesindeki hem de yol seviyesindeki parametreleri birleştir
                operation_params = details.get('parameters', [])
                all_params = path_level_params + operation_params

                endpoint_info = {
                    "selected": False,
                    "method": method.upper(),
                    "path": path,
                    "summary": details.get("summary", "Açıklama yok."),
                    # Gelecekte engine'in kullanması için parametreleri de ekleyebiliriz
                    "parameters": all_params
                }
                grouped_endpoints[method.upper()].append(endpoint_info)
        return grouped_endpoints
    except Exception as e:
        # Hata ayıklama için daha detaylı loglama
        print(f"!!! SWAGGER SERVICE HATASI: {type(e).__name__} - {e} !!!")
        raise ServiceConnectionError(service_name=f"Swagger URL ({url})", original_error=str(e))