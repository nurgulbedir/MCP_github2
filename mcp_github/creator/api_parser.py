import asyncio
import time
import requests
import json
from typing import Dict, List, Any, Optional, Union
from urllib.parse import urljoin, urlparse
import re

# Utils sınıfınızın mevcut olduğunu varsayıyoruz
from utils import Logger


class OpenAPIParser:
    """
    OpenAPI/Swagger spesifikasyonunu ayrıştırmak ve bir API istemcisi oluşturmak için kullanılır.
    $ref referanslarını çözme, temel bilgileri, güvenlik şemalarını ve tüm uç noktaları çıkarma yeteneğine sahiptir.
    """
    print("burada")
    def __init__(self):
        self.logger = Logger()
        self.spec: Optional[Dict[str, Any]] = None
        self.base_url: str = ""
        self.info: Dict[str, Any] = {}
        self.security_schemes: Dict[str, Any] = {}
        self.paths: Dict[str, Any] = {}
        self._components: Dict[str, Any] = {}  # $ref çözümlemesi için bileşenler

    def load_spec(self, url: str) -> bool:
        """
        OpenAPI spesifikasyonunu verilen URL'den yükler.
        Temel bilgileri, güvenlik şemalarını çıkarır ve referansları çözümlemek için bileşenleri saklar.

        Args:
            url: Swagger/OpenAPI JSON URL'si.

        Returns:
            Spesifikasyonun başarıyla yüklenip yüklenmediğini belirten bir boolean.
        """
        try:
            self.logger.info(f"API spesifikasyonu yükleniyor: {url}")
            response = requests.get(url, timeout=30)
            response.raise_for_status()  # HTTP hataları için istisna fırlat

            self.spec = response.json()

            # $ref çözümlemesi için bileşenleri sakla
            self._components = self.spec.get('components', {})

            self._parse_basic_info()
            self._parse_security_schemes()
            self._extract_base_url(url)

            self.logger.info(f"API spesifikasyonu başarıyla yüklendi: {self.info.get('title', 'Bilinmiyor')}")
            self.logger.debug(f"Base URL: {self.base_url}")
            return True

        except requests.exceptions.Timeout:
            self.logger.error(f"API spesifikasyonunu alma zaman aşımına uğradı: {url}")
            raise Exception(f"API spesifikasyonu yüklenemedi (Zaman Aşımı): {url}")
        except requests.exceptions.ConnectionError:
            self.logger.error(f"API spesifikasyonunu alırken bağlantı hatası: {url}")
            raise Exception(f"API spesifikasyonu yüklenemedi (Bağlantı Hatası): {url}")
        except requests.RequestException as e:
            self.logger.error(f"API spesifikasyonunu alırken istek hatası: {str(e)}")
            raise Exception(f"API spesifikasyonu yüklenemedi: {str(e)}")
        except json.JSONDecodeError as e:
            self.logger.error(f"API spesifikasyonunda geçersiz JSON formatı: {str(e)}")
            raise Exception(f"Geçersiz JSON formatı: {str(e)}")
        except Exception as e:
            self.logger.error(f"Beklenmeyen hata: {str(e)}")
            raise Exception(f"Beklenmeyen hata oluştu: {str(e)}")

    def _parse_basic_info(self):
        """Spesifikasyondan temel API bilgilerini (başlık, sürüm) ayrıştırır."""
        if not self.spec:
            return

        self.info = self.spec.get('info', {})

        # Base URL'i belirle (OpenAPI 3.0 veya Swagger 2.0)
        if 'servers' in self.spec and self.spec['servers']:
            # OpenAPI 3.0
            self.base_url = self.spec['servers'][0].get('url', '')
        elif 'host' in self.spec:
            # Swagger 2.0
            scheme = self.spec.get('schemes', ['https'])[0]
            host = self.spec['host']
            base_path = self.spec.get('basePath', '')
            self.base_url = f"{scheme}://{host}{base_path}".rstrip('/')

    print("burada2")
    def _parse_security_schemes(self):
        """Spesifikasyondan güvenlik şemalarını (örneğin API Anahtarı, OAuth2) ayrıştırır."""
        if not self.spec:
            return

        # OpenAPI 3.0
        if 'components' in self.spec and 'securitySchemes' in self.spec['components']:
            self.security_schemes = self.spec['components']['securitySchemes']
        # Swagger 2.0
        elif 'securityDefinitions' in self.spec:
            self.security_schemes = self.spec['securityDefinitions']

        self.logger.debug(f"Ayrıştırılan güvenlik şemaları: {list(self.security_schemes.keys())}")

    def _extract_base_url(self, original_url: str):
        """
        Eğer spesifikasyonda belirtilmemişse, orijinal URL'den temel URL'i çıkarır.
        """
        if not self.base_url:
            parsed = urlparse(original_url)
            self.base_url = f"{parsed.scheme}://{parsed.netloc}".rstrip('/')
            self.logger.debug(f"Orijinal URL'den çıkarılan Base URL: {self.base_url}")

    def _resolve_ref(self, ref_object: Dict[str, Any]) -> Dict[str, Any]:
        """
        '$ref' referanslarını çözer ve referans verilen bileşeni döndürür.

        Args:
            ref_object: '$ref' anahtarı içeren bir sözlük.

        Returns:
            Çözümlenmiş bileşen nesnesi.
        """
        ref_path = ref_object.get('$ref')
        if not ref_path or not self._components:
            return ref_object

        # Örnek: #/components/schemas/User veya #/components/parameters/userId
        path_parts = ref_path.split('/')

        current_component = self.spec  # Bazen doğrudan spec içinde de referanslar olabilir
        if path_parts[0] == '#':  # Yerel referans
            for part in path_parts[1:]:
                if current_component and part in current_component:
                    current_component = current_component[part]
                else:
                    self.logger.warning(f"'$ref' yolu bulunamadı: {ref_path}")
                    return ref_object  # Çözülemezse orijinalini döndür
            return current_component

        self.logger.warning(f"Harici '$ref' referansları henüz desteklenmiyor: {ref_path}")
        return ref_object

    def parse_endpoints(self) -> Dict[str, Dict[str, Any]]:
        """
        Tüm API uç noktalarını ayrıştırır ve yapılandırılmış bir sözlük olarak döndürür.
        Her uç nokta HTTP metodu ve yolu için ayrıntılı bilgi içerir.

        Returns:
            Anahtarı uç nokta kimliği olan uç noktaların bir sözlüğü.
        """
        if not self.spec:
            self.logger.error("Spesifikasyon yüklenmediği için uç noktalar ayrılamadı.")
            raise Exception("Spesifikasyon yüklenmediği için uç noktalar ayrılamadı.")

        endpoints = {}
        paths = self.spec.get('paths', {})

        for path, path_item in paths.items():
            # '$ref' path item'ları için
            if '$ref' in path_item:
                path_item = self._resolve_ref(path_item)
                if not path_item:  # Çözülemezse devam et
                    self.logger.warning(f"Path item için '$ref' çözülemedi: {path}")
                    continue

            for method, operation in path_item.items():
                if method.lower() in ['get', 'post', 'put', 'delete', 'patch', 'head', 'options']:
                    # '$ref' operation item'ları için
                    if '$ref' in operation:
                        operation = self._resolve_ref(operation)
                        if not operation:  # Çözülemezse devam et
                            self.logger.warning(f"Operation için '$ref' çözülemedi: {path} {method}")
                            continue

                    # operationId yoksa varsayılan bir kimlik oluştur
                    endpoint_id = operation.get('operationId')
                    if not endpoint_id:
                        # Yol ve metodu kullanarak okunabilir bir kimlik oluştur
                        clean_path = re.sub(r'[^a-zA-Z0-9_]', '_', path).strip('_')
                        endpoint_id = f"{method.lower()}_{clean_path}"
                        self.logger.debug(f"operationId bulunamadı, varsayılan olarak '{endpoint_id}' kullanılıyor.")

                    if endpoint_id in endpoints:
                        self.logger.warning(f"Çift operationId tespit edildi: {endpoint_id}. Atlanıyor.")
                        continue  # Aynı ID'ye sahip uç noktaları atla

                    try:
                        endpoints[endpoint_id] = self._parse_single_endpoint(
                            path, method.upper(), operation
                        )
                    except Exception as e:
                        self.logger.error(f"Uç nokta '{path}' ({method}) ayrıştırılırken hata oluştu: {str(e)}")
                        # Tek bir uç nokta hatası tüm süreci durdurmamalı
                        continue

        self.logger.info(f"Toplam {len(endpoints)} uç nokta ayrıştırıldı.")
        return endpoints

    print("burada3")
    def _parse_single_endpoint(self, path: str, method: str, operation: Dict[str, Any]) -> Dict[str, Any]:
        print("single giriş")
        """
        Tek bir API uç noktasını detaylı bir şekilde ayrıştırır.
        Parametreleri (yol, sorgu, başlık), istek gövdesini ve güvenlik ayarlarını içerir.

        Args:
            path: API yolu (örn: /users/{id}).
            method: HTTP metodu (örn: GET, POST).
            operation: OpenAPI operasyon nesnesi.

        Returns:
            Ayrıştırılmış uç nokta detaylarının bir sözlüğü.
        """
        print("burada endpoint giriş")
        endpoint = {
            'path': path,
            'method': method,
            'operationId': operation.get('operationId', ''),
            'summary': operation.get('summary', ''),
            'description': operation.get('description', ''),
            'tags': operation.get('tags', []),
            'path_params': {},
            'query_params': {},
            'header_params': {},
            'request_body': None,
            'responses': operation.get('responses', {}),
            'security': operation.get('security', [])
        }
        print("burada parametre giriş")
        # Parametreleri ayrıştır
        parameters = operation.get('parameters', [])
        for param in parameters:
            # Parametre referanslarını çözümle
            if '$ref' in param:
                param = self._resolve_ref(param)
                if not param:
                    self.logger.warning(f"Parametre '$ref' çözülemedi: {param}")
                    continue
            print("burada4")
            param_name = param['name']
            param_info = {
                'description': param.get('description', ''),
                'required': param.get('required', False),
                'type': self._get_param_type(param),  # Daha akıllı tip çıkarma
                'format': param.get('format'),  # sayısal formatlar için
                'example': param.get('example', param.get('schema', {}).get('example', None))
            }

            param_location = param.get('in', '')
            if param_location == 'path':
                endpoint['path_params'][param_name] = param_info
            elif param_location == 'query':
                endpoint['query_params'][param_name] = param_info
            elif param_location == 'header':
                endpoint['header_params'][param_name] = param_info
            elif param_location == 'cookie':
                # Cookie parametreleri için özel bir işlem yapılabilir
                self.logger.debug(f"Cookie parametresi atlandı: {param_name}")
                print("burada7")
        # İstek gövdesini ayrıştır
        if 'requestBody' in operation:
            # İstek gövdesi referanslarını çözümle
            request_body_obj = operation['requestBody']
            if '$ref' in request_body_obj:
                request_body_obj = self._resolve_ref(request_body_obj)
                if not request_body_obj:
                    self.logger.warning(f"Request body '$ref' çözülemedi: {operation.get('operationId', path)}")

            endpoint['request_body'] = self._parse_request_body(request_body_obj)

        return endpoint
        print("burada4")
    def _get_param_type(self, param: Dict[str, Any]) -> str:
        """
        Parametre nesnesinden tip bilgisini çıkarır.
        Schema içindeki tip bilgisini önceliklendirir.
        """
        schema = param.get('schema', {})
        # Eğer schema da bir ref ise onu çözümle
        if '$ref' in schema:
            schema = self._resolve_ref(schema)

        # OpenAPI 3.0'da schema kullanılır
        if 'type' in schema:
            return schema['type']
        # Swagger 2.0'da doğrudan param içinde type olabilir
        elif 'type' in param:
            return param['type']
        return 'string'  # Varsayılan olarak string döndür

    def _parse_request_body(self, request_body: Dict[str, Any]) -> Dict[str, Any]:
        """
        İstek gövdesi şemasını ayrıştırır. Birden fazla içerik tipi arasında seçim yapar.

        Args:
            request_body: OpenAPI istek gövdesi nesnesi.

        Returns:
            İçerik tipi, şema ve diğer detayları içeren bir sözlük.
        """
        content = request_body.get('content', {})
        body_info = {
            'required': request_body.get('required', False),
            'description': request_body.get('description', '')
        }

        # Tercih sırasına göre içerik tipleri
        preferred_content_types = [
            'application/json',
            'application/x-www-form-urlencoded',
            'multipart/form-data',
            'text/plain'
        ]

        for content_type in preferred_content_types:
            if content_type in content:
                schema = content[content_type].get('schema', {})
                if '$ref' in schema:  # Schema'da da ref olabilir
                    schema = self._resolve_ref(schema)

                body_info.update({
                    'content_type': content_type,
                    'schema': schema
                })
                self.logger.debug(f"Request body için {content_type} tipi seçildi.")
                return body_info

        # Fallback - ilk mevcut içerik tipini al
        if content:
            first_content_type = list(content.keys())[0]
            schema = content[first_content_type].get('schema', {})
            if '$ref' in schema:
                schema = self._resolve_ref(schema)

            body_info.update({
                'content_type': first_content_type,
                'schema': schema
            })
            self.logger.debug(f"Request body için varsayılan {first_content_type} tipi seçildi.")
            return body_info
        print("burada5")
        self.logger.debug("Request body için içerik tipi bulunamadı.")
        return {}

    def generate_client_code(self, endpoints: Dict[str, Dict[str, Any]], class_name: str = "GeneratedAPIClient") -> str:
        """
        Ayrıştırılan uç noktalardan otomatik olarak bir API istemci sınıfı kodu oluşturur.
        Oluşturulan sınıf, HTTP isteklerini yapar ve yanıtları işler.

        Args:
            endpoints: Oluşturulacak uç noktaların sözlüğü.
            class_name: Oluşturulacak Python sınıfının adı.

        Returns:
            Oluşturulan Python istemci kodu (string).
        """
        imports = """import requests
import json
import time
from typing import Dict, Any, Optional, List, Union
import logging
from urllib.parse import urljoin
import re

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)
"""

        class_template = f"""
class {class_name}:
    \"\"\"
    Otomatik oluşturulan API İstemcisi - OpenAPI spesifikasyonundan türetilmiştir.
    Bu istemci, HTTP isteklerini yönetir ve belirli uç noktalar için kolay erişim sağlar.
    \"\"\"

    def __init__(self, base_url: str = "{self.base_url}", auth_token: Optional[str] = None, **kwargs):
        \"\"\"
        API istemcisini başlatır.

        Args:
            base_url: API'nin temel URL'si.
            auth_token: Bearer token şeklinde kimlik doğrulama token'ı (isteğe bağlı).
            **kwargs: requests.Session'a iletilecek ek argümanlar.
        \"\"\"
        self.base_url = base_url.rstrip('/')
        self.session = requests.Session()

        # Varsayılan başlıkları ayarla
        self.session.headers.update({{
            'Accept': 'application/json',
            'User-Agent': 'Python-GeneratedAPIClient/1.0',
            **kwargs.pop('headers', {{}}) # kwargs içindeki headers'ı da dahil et
        }})

        # Sağlanırsa kimlik doğrulama token'ını ekle
        if auth_token:
            self.session.headers['Authorization'] = f'Bearer {{auth_token}}'

        # Kalan kwargs'ı session'a uygula (örneğin timeout, verify)
        for key, value in kwargs.items():
            setattr(self.session, key, value)

        logger.info(f"{class_name} istemcisi başlatıldı. Base URL: {{self.base_url}}")

    def _make_request(self, method: str, path_template: str, path_params: Dict[str, Any], 
                      query_params: Optional[Dict[str, Any]] = None, 
                      json_data: Optional[Dict[str, Any]] = None, 
                      form_data: Optional[Dict[str, Any]] = None, 
                      files: Optional[Dict[str, Any]] = None,
                      custom_headers: Optional[Dict[str, str]] = None,
                      **kwargs) -> Dict[str, Any]:
        \"\"\"
        Hata yönetimi ile HTTP isteği yapar.
        \"\"\"
        # Path parametrelerini URL'ye yerleştir
        endpoint_path = path_template
        for param_name, param_value in path_params.items():
            endpoint_path = endpoint_path.replace(f"{{{{param_name}}}}", str(param_value))

        # Eksik path parametrelerini kontrol et
        missing_params = re.findall(r'{{([^}}]+)}}', endpoint_path)
        if missing_params:
            logger.error(f"Eksik path parametreleri: {{', '.join(missing_params)}}")
            return {{'status': 'error', 'error': f"Eksik path parametreleri: {{', '.join(missing_params)}}"}}

        # URL'yi doğru şekilde birleştir
        if self.base_url.endswith('/') and endpoint_path.startswith('/'):
            url = self.base_url[:-1] + endpoint_path
        elif not self.base_url.endswith('/') and not endpoint_path.startswith('/'):
            url = self.base_url + '/' + endpoint_path
        else:
            url = self.base_url + endpoint_path

        headers = self.session.headers.copy()
        if custom_headers:
            headers.update(custom_headers)

        request_kwargs = {{'params': query_params, 'headers': headers, **kwargs}}

        if json_data is not None:
            request_kwargs['json'] = json_data
            headers['Content-Type'] = 'application/json'
        elif form_data is not None:
            request_kwargs['data'] = form_data
            headers['Content-Type'] = 'application/x-www-form-urlencoded'
        elif files is not None:
            request_kwargs['files'] = files
            print("burada5")
        start_time = time.time()
        try:
            response = self.session.request(method, url, **request_kwargs)
            elapsed = time.time() - start_time
            response.raise_for_status()

            if response.status_code == 204:  # İçerik Yok
                return {{'status': 'success', 'data': None, 'status_code': 204, 'elapsed': elapsed}}

            # Yanıt JSON ise parse et, değilse raw metin olarak al
            try:
                data = response.json()
            except json.JSONDecodeError:
                data = response.text

            logger.info(f"İstek başarılı: {{method}} {{url}} - {{response.status_code}} ({{elapsed:.2f}}s)")
            return {{'status': 'success', 'data': data, 'status_code': response.status_code, 'headers': dict(response.headers), 'elapsed': elapsed}}

        except requests.exceptions.HTTPError as e:
            elapsed = time.time() - start_time
            error_details = {{'status': 'error', 'error': str(e), 'status_code': e.response.status_code if e.response else None, 'elapsed': elapsed}}
            if e.response is not None:
                try:
                    error_details['data'] = e.response.json()
                except json.JSONDecodeError:
                    error_details['data'] = e.response.text
            logger.error(f"HTTP hatası: {{method}} {{url}} - {{e.response.status_code if e.response else 'Bilinmiyor'}} - {{error_details.get('data', str(e))}}")
            return error_details
        except requests.RequestException as e:
            elapsed = time.time() - start_time
            logger.error(f"İstek hatası: {{str(e)}}")
            return {{'status': 'error', 'error': str(e), 'status_code': None, 'elapsed': elapsed}}
        except Exception as e:
            elapsed = time.time() - start_time
            logger.error(f"Beklenmeyen hata: {{str(e)}}")
            return {{'status': 'error', 'error': f'Beklenmeyen hata: {{str(e)}}', 'status_code': None, 'elapsed': elapsed}}

"""
        # Her uç nokta için metot oluştur
        methods = []
        for endpoint_id, endpoint_data in endpoints.items():
            method_code = self._generate_method_code(endpoint_id, endpoint_data)
            methods.append(method_code)

        full_code = imports + class_template + "\n".join(methods) + "\n"

        return full_code

    def _generate_method_code(self, endpoint_id: str, endpoint_data: Dict[str, Any]) -> str:
        """Tek bir uç nokta için Python metot kodu oluşturur."""

        # Metot adını oluştur (Python stiline uygun)
        method_name = re.sub(r'[^a-zA-Z0-9_]', '_', endpoint_id).lower()
        method_name = re.sub(r'_+', '_', method_name).strip('_')

        # Parametre imzasını oluştur
        params = ["self"]
        path_params_call = []
        query_params_call = []
        request_body_param = None

        # Path parametreleri
        for param_name, param_info in endpoint_data.get('path_params', {}).items():
            # Path parametreleri her zaman gereklidir ve string olmalıdır
            params.append(f"{param_name}: str")
            path_params_call.append(f"'{param_name}': {param_name}")

        # Query parametreleri
        for param_name, param_info in endpoint_data.get('query_params', {}).items():
            py_type = self._map_openapi_type_to_python(param_info.get('type', 'string'))
            if param_info.get('required'):
                params.append(f"{param_name}: {py_type}")
            else:
                params.append(f"{param_name}: Optional[{py_type}] = None")
            query_params_call.append(
                f'        if {param_name} is not None: query_params["{param_name}"] = {param_name}')

        # İstek gövdesi
        if endpoint_data.get('request_body'):
            content_type = endpoint_data['request_body'].get('content_type', 'application/json')
            if content_type == 'application/json':
                request_body_param = "json_data: Optional[Dict[str, Any]] = None"
            elif content_type == 'application/x-www-form-urlencoded':
                request_body_param = "form_data: Optional[Dict[str, Any]] = None"
            elif content_type == 'multipart/form-data':
                request_body_param = "files: Optional[Dict[str, Any]] = None"
            else:
                request_body_param = "data: Optional[Any] = None"

            params.append(request_body_param)

        # Ek kwargs'ı her zaman sona ekle
        params.append("custom_headers: Optional[Dict[str, str]] = None")
        params.append("**kwargs")
        params_str = ", ".join(params)

        # Metot gövdesi
        path_template = endpoint_data['path']
        http_method = endpoint_data['method']

        # Path parametre sözlüğü oluştur
        path_params_dict_str = "{" + ", ".join(path_params_call) + "}"

        # Request body için parametre çağırma
        request_body_call_arg = ""
        if request_body_param:
            if "json_data" in request_body_param:
                request_body_call_arg = "json_data=json_data,"
            elif "form_data" in request_body_param:
                request_body_call_arg = "form_data=form_data,"
            elif "files" in request_body_param:
                request_body_call_arg = "files=files,"
            elif "data" in request_body_param:
                request_body_call_arg = "json_data=data,"

        method_template = f'''
    def {method_name}({params_str}) -> Dict[str, Any]:
        \"\"\"
        {endpoint_data.get('summary', 'API uç noktası')}

        {endpoint_data.get('description', '')}

        HTTP Method: {http_method}
        Path: {path_template}
        \"\"\"
        path_params = {path_params_dict_str}

        query_params = {{}}
{chr(10).join(query_params_call) if query_params_call else ''}

        return self._make_request(
            "{http_method}",
            "{path_template}",
            path_params=path_params,
            query_params=query_params,
            {request_body_call_arg}
            custom_headers=custom_headers,
            **kwargs
        )
'''
        return method_template

    def _map_openapi_type_to_python(self, openapi_type: str) -> str:
        """OpenAPI tiplerini Python tiplerine eşler."""
        type_map = {
            "string": "str",
            "integer": "int",
            "number": "float",
            "boolean": "bool",
            "array": "List[Any]",
            "object": "Dict[str, Any]"
        }
        return type_map.get(openapi_type, "Any")


class GitHubAPIGenerator:
    """GitHub API için bir istemci oluşturan bir yardımcı sınıf."""

    def __init__(self):
        self.parser = OpenAPIParser()
        self.logger = Logger()

    async def generate_github_client(self, output_file: str = 'github_api_client.py') -> str:
        """
        GitHub REST API için tam özellikli bir istemci oluşturur.
        Spesifikasyonu yükler, uç noktaları ayrıştırır ve Python istemci kodunu üretir.

        Args:
            output_file: Oluşturulan istemci kodunun kaydedileceği dosya adı.

        Returns:
            Başarı veya hata mesajı.
        """
        github_spec_url = "https://raw.githubusercontent.com/github/rest-api-description/refs/heads/main/descriptions/api.github.com/api.github.com.2022-11-28.json"

        self.logger.info("🔄 GitHub API spesifikasyonu yükleniyor...")
        try:
            # load_spec'i senkron çağrı olarak await asyncio.to_thread ile sarmalıyoruz
            await asyncio.to_thread(self.parser.load_spec, github_spec_url)
        except Exception as e:
            return f"❌ GitHub API spesifikasyonu yüklenemedi: {str(e)}"

        self.logger.info("📋 Uç noktalar ayrıştırılıyor...")
        try:
            endpoints = await asyncio.to_thread(self.parser.parse_endpoints)
        except Exception as e:
            return f"❌ Uç noktalar ayrıştırılırken hata oluştu: {str(e)}"

        self.logger.info(f"✅ {len(endpoints)} uç nokta bulundu.")

        # Çok büyük bir dosya oluşturmamak için sadece belirli uç noktaları seç
        selected_endpoints = {}
        # GitHub API çok büyük, bu yüzden daha seçici olalım
        endpoint_limit = 20  # Maksimum 20 endpoint

        for endpoint_id, endpoint_data in endpoints.items():
            if len(selected_endpoints) >= endpoint_limit:
                break

            path = endpoint_data['path']
            # Kullanıcı, Repo, Org ve Emojilerle ilgili temel ve ilginç uç noktaları dahil et
            if ('/users/' in path and 'followers' not in path and 'following' not in path) or \
                    (path.startswith('/user') and '/repos' not in path) or \
                    (path.startswith('/repos/') and (
                            '/{owner}/{repo}/issues' in path or '/{owner}/{repo}/pulls' in path or '/{owner}/{repo}/contents' in path)) or \
                    ('/emojis' in path) or \
                    ('/zen' in path) or \
                    ('/orgs/' in path and '/members' in path):
                selected_endpoints[endpoint_id] = endpoint_data
            elif len(selected_endpoints) < endpoint_limit / 2 and (
                    path.startswith('/user') or path.startswith('/orgs')):
                selected_endpoints[endpoint_id] = endpoint_data

        self.logger.info(f"🎯 {len(selected_endpoints)} uç nokta seçildi.")

        # İstemci kodu oluştur
        self.logger.info("💻 İstemci kodu oluşturuluyor...")
        try:
            client_code = self.parser.generate_client_code(selected_endpoints, class_name="GitHubAPIClient")
        except Exception as e:
            return f"❌ İstemci kodu oluşturulurken hata oluştu: {str(e)}"

        # Kodu dosyaya kaydet
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(client_code)
            self.logger.info(f"✅ GitHub API İstemcisi başarıyla oluşturuldu: {output_file}")
            self.logger.info(f"📏 Kod uzunluğu: {len(client_code.splitlines())} satır")
            return f"✅ GitHub API İstemcisi başarıyla oluşturuldu: {output_file}"
        except IOError as e:
            self.logger.error(f"Oluşturulan istemci kodu dosyaya yazılamadı: {str(e)}")
            return f"❌ Oluşturulan istemci kodu dosyaya yazılamadı: {str(e)}"


# Test fonksiyonu (isteğe bağlı)
async def main():
    """Test fonksiyonu"""
    generator = GitHubAPIGenerator()
    result = await generator.generate_github_client()
    print(result)


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())