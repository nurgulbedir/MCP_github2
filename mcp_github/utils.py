"""
Utility Functions
Yardımcı fonksiyonlar ve ortak sınıflar
"""

import logging
import json
import os
from typing import Dict, Any, Optional
from datetime import datetime


class Logger:
    """Centralized logging utility"""

    def __init__(self, name: str = "SwaggerAPITool"):
        self.logger = logging.getLogger(name)

        if not self.logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.INFO)

    def info(self, message: str):
        self.logger.info(message)

    def error(self, message: str):
        self.logger.error(message)

    def warning(self, message: str):
        self.logger.warning(message)

    def debug(self, message: str):
        self.logger.debug(message)


class ConfigManager:
    """Configuration management utility"""

    def __init__(self, config_file: str = "config.json"):
        self.config_file = config_file
        self.config = self._load_config()

    def _load_config(self) -> Dict[str, Any]:
        """Konfigürasyon dosyasını yükle"""
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r') as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                return {}
        return {}

    def save_config(self, config: Dict[str, Any]):
        """Konfigürasyonu kaydet"""
        try:
            with open(self.config_file, 'w') as f:
                json.dump(config, f, indent=2)
            return True
        except IOError:
            return False

    def get(self, key: str, default: Any = None) -> Any:
        """Konfigürasyon değeri al"""
        return self.config.get(key, default)

    def set(self, key: str, value: Any):
        """Konfigürasyon değeri set et"""
        self.config[key] = value


class ParameterValidator:
    """Parameter validation utility"""

    @staticmethod
    def validate_required_params(
            endpoint: Dict[str, Any],
            provided_params: Dict[str, Any]
    ) -> tuple[bool, list[str]]:
        """
        Gerekli parametrelerin sağlanıp sağlanmadığını kontrol et

        Args:
            endpoint: Endpoint details
            provided_params: User-provided parameters

        Returns:
            Tuple of (is_valid, missing_params_list)
        """
        missing_params = []

        # Required path parameters
        for param_name, param_info in endpoint.get('path_params', {}).items():
            if param_info.get('required', True):  # Path params genelde required
                if param_name not in provided_params.get('path', {}):
                    missing_params.append(f"path.{param_name}")

        # Required query parameters
        for param_name, param_info in endpoint.get('query_params', {}).items():
            if param_info.get('required', False):
                if param_name not in provided_params.get('query', {}):
                    missing_params.append(f"query.{param_name}")

        # Required request body
        request_body = endpoint.get('request_body', {})
        if request_body.get('required', False):
            if not provided_params.get('body'):
                missing_params.append("request_body")

        return len(missing_params) == 0, missing_params

    @staticmethod
    def get_parameter_type(param_info: Dict[str, Any]) -> str:
        """Parameter tipini belirle"""
        return param_info.get('type', param_info.get('schema', {}).get('type', 'string'))


class ResponseFormatter:
    """Response formatting utility"""

    @staticmethod
    def format_json_response(data: Any, indent: int = 2) -> str:
        """JSON response'unu güzel formatla"""
        try:
            if isinstance(data, (dict, list)):
                return json.dumps(data, indent=indent, ensure_ascii=False)
            else:
                return str(data)
        except Exception:
            return str(data)

    @staticmethod
    def get_response_summary(response: Dict[str, Any]) -> str:
        """Response özeti oluştur"""
        if response.get('error'):
            return f"❌ Error: {response.get('message', 'Unknown error')}"

        status_code = response.get('status_code')
        response_time = response.get('response_time', 0)

        status_emoji = "✅" if 200 <= status_code < 300 else "⚠️" if 400 <= status_code < 500 else "❌"

        return f"{status_emoji} {status_code} | {response_time:.2f}s"


def format_endpoint_title(endpoint: Dict[str, Any]) -> str:
    """Endpoint için güzel başlık oluştur"""
    method = endpoint['method'].upper()
    path = endpoint['path']
    summary = endpoint.get('summary', '')

    if summary:
        return f"{method} {path} - {summary}"
    else:
        return f"{method} {path}"


def safe_json_loads(text: str) -> tuple[bool, Any]:
    """
    Güvenli JSON parse

    Args:
        text: JSON string

    Returns:
        Tuple of (success, parsed_data_or_error_message)
    """
    try:
        return True, json.loads(text)
    except json.JSONDecodeError as e:
        return False, f"JSON parse hatası: {str(e)}"