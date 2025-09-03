"""
API Client
HTTP isteklerini yönetir ve endpoint fonksiyonlarını oluşturur
"""

import httpx
import time
from typing import Dict, Any, Optional, Union
from urllib.parse import urljoin
import json
import re

from auth_handler import AuthHandler
from utils import Logger


class APIClient:
    """HTTP client for API requests"""

    def __init__(self, base_url: str, auth_config: Optional[Dict[str, Any]] = None):
        self.base_url = base_url.rstrip('/')
        self.auth_config = auth_config or {}
        self.auth_handler = AuthHandler()
        self.logger = Logger()

        # HTTP client setup
        self.client = httpx.Client(
            timeout=30.0,
            follow_redirects=True
        )

    def execute_request(
            self,
            endpoint: Dict[str, Any],
            params: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        API request'i çalıştır

        Args:
            endpoint: Endpoint bilgileri
            params: Request parametreleri (path, query, header, body)

        Returns:
            Response details including status, headers, data, and timing
        """
        try:
            # URL oluştur
            url = self._build_url(endpoint['path'], params.get('path', {}))

            # Headers oluştur
            headers = self._build_headers(
                endpoint.get('header_params', {}),
                params.get('header', {}),
                endpoint.get('request_body', {})
            )

            # Query parameters
            query_params = params.get('query', {})

            # Request body
            request_data = params.get('body')

            # Request'i gönder
            start_time = time.time()

            response = self.client.request(
                method=endpoint['method'],
                url=url,
                headers=headers,
                params=query_params,
                json=request_data if request_data else None
            )

            end_time = time.time()
            response_time = end_time - start_time

            # Response parse et
            return self._parse_response(response, response_time)

        except httpx.RequestError as e:
            self.logger.error(f"Request error: {str(e)}")
            return {
                'error': True,
                'message': f"Request hatası: {str(e)}",
                'status_code': None,
                'data': None,
                'headers': {},
                'response_time': 0
            }
        except Exception as e:
            self.logger.error(f"Unexpected error in request: {str(e)}")
            return {
                'error': True,
                'message': f"Beklenmeyen hata: {str(e)}",
                'status_code': None,
                'data': None,
                'headers': {},
                'response_time': 0
            }

    def _build_url(self, path: str, path_params: Dict[str, Any]) -> str:
        """
        Path parametreleri ile URL oluştur

        Args:
            path: API path template (e.g., /users/{id})
            path_params: Path parameters dict

        Returns:
            Complete URL with path parameters substituted
        """
        # Path parametrelerini yerine koy
        final_path = path
        for param_name, param_value in path_params.items():
            pattern = f"{{{param_name}}}"
            final_path = final_path.replace(pattern, str(param_value))

        # Eksik path parametrelerini kontrol et
        missing_params = re.findall(r'\{([^}]+)\}', final_path)
        if missing_params:
            raise ValueError(f"Eksik path parametreleri: {', '.join(missing_params)}")

        return urljoin(self.base_url, final_path.lstrip('/'))

    def _build_headers(
            self,
            header_params_schema: Dict[str, Any],
            header_params: Dict[str, Any],
            request_body_schema: Dict[str, Any]
    ) -> Dict[str, str]:
        """
        Request headers'ını oluştur

        Args:
            header_params_schema: Header parameters schema from OpenAPI
            header_params: User-provided header values
            request_body_schema: Request body schema for content-type

        Returns:
            Complete headers dict
        """
        headers = {}

        # Default headers
        headers['User-Agent'] = 'SwaggerAPITool/1.0'

        # Content-Type header (request body varsa)
        if request_body_schema:
            content_type = request_body_schema.get('content_type', 'application/json')
            headers['Content-Type'] = content_type

        # Custom header parameters
        for param_name, param_value in header_params.items():
            headers[param_name] = str(param_value)

        # Authentication headers
        auth_headers = self.auth_handler.get_auth_headers(self.auth_config)
        headers.update(auth_headers)

        return headers

    def _parse_response(self, response: httpx.Response, response_time: float) -> Dict[str, Any]:
        """
        HTTP response'unu parse et

        Args:
            response: httpx Response object
            response_time: Request duration in seconds

        Returns:
            Parsed response details
        """
        try:
            # JSON response'u parse etmeyi dene
            try:
                data = response.json()
            except json.JSONDecodeError:
                # JSON değilse text olarak al
                data = response.text

        except Exception:
            data = None

        return {
            'error': False,
            'status_code': response.status_code,
            'headers': dict(response.headers),
            'data': data,
            'response_time': response_time,
            'url': str(response.url)
        }

    def generate_function_code(self, endpoint: Dict[str, Any]) -> str:
        """
        Endpoint için Python function kodu oluştur

        Args:
            endpoint: Endpoint details

        Returns:
            Generated Python function code as string
        """
        function_name = endpoint.get('operationId',
                                     f"{endpoint['method'].lower()}_{endpoint['path'].replace('/', '_')}")
        function_name = re.sub(r'[^a-zA-Z0-9_]', '_', function_name)

        # Function signature oluştur
        params = []

        # Path parameters (required)
        for param_name in endpoint.get('path_params', {}):
            params.append(f"{param_name}: str")

        # Query parameters (optional)
        for param_name, param_info in endpoint.get('query_params', {}).items():
            if param_info.get('required'):
                params.append(f"{param_name}: str")
            else:
                params.append(f"{param_name}: Optional[str] = None")

        # Request body
        if endpoint.get('request_body'):
            params.append("data: Optional[Dict[str, Any]] = None")

        params_str = ", ".join(params)

        # Function code oluştur
        code = f'''
def {function_name}({params_str}) -> Dict[str, Any]:
    """
    {endpoint.get('summary', 'API endpoint')}

    {endpoint.get('description', '')}

    Method: {endpoint['method']}
    Path: {endpoint['path']}
    """
    # Implementation would be here
    # This is a generated function template
    pass
'''

        return code

    def __del__(self):
        """Cleanup"""
        if hasattr(self, 'client'):
            self.client.close()