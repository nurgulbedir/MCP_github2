"""
Authentication Handler
Farklı authentication türlerini yönetir
"""

from typing import Dict, Any, Optional
import base64

from utils import Logger


class AuthHandler:
    """Authentication handler for different auth types"""

    def __init__(self):
        self.logger = Logger()

    def get_auth_headers(self, auth_config: Dict[str, Any]) -> Dict[str, str]:
        """
        Authentication konfigürasyonuna göre headers oluştur

        Args:
            auth_config: Authentication configuration

        Returns:
            Authentication headers dict
        """
        if not auth_config:
            return {}

        auth_type = auth_config.get('type', '').lower()
        scheme = auth_config.get('scheme', {})

        try:
            if self._is_bearer_token(scheme):
                return self._get_bearer_headers(auth_config)
            elif self._is_api_key(scheme):
                return self._get_api_key_headers(auth_config)
            elif self._is_basic_auth(scheme):
                return self._get_basic_auth_headers(auth_config)
            else:
                self.logger.warning(f"Unsupported auth type: {auth_type}")
                return {}

        except Exception as e:
            self.logger.error(f"Auth header generation failed: {str(e)}")
            return {}

    def _is_bearer_token(self, scheme: Dict[str, Any]) -> bool:
        """Bearer token authentication'ı kontrol et"""
        return (
                scheme.get('type') == 'http' and
                scheme.get('scheme', '').lower() == 'bearer'
        )

    def _is_api_key(self, scheme: Dict[str, Any]) -> bool:
        """API key authentication'ı kontrol et"""
        return scheme.get('type') == 'apiKey'

    def _is_basic_auth(self, scheme: Dict[str, Any]) -> bool:
        """Basic authentication'ı kontrol et"""
        return (
                scheme.get('type') == 'http' and
                scheme.get('scheme', '').lower() == 'basic'
        )

    def _get_bearer_headers(self, auth_config: Dict[str, Any]) -> Dict[str, str]:
        """Bearer token headers oluştur"""
        token = auth_config.get('token')
        if not token:
            raise ValueError("Bearer token bulunamadı")

        return {'Authorization': f'Bearer {token}'}

    def _get_api_key_headers(self, auth_config: Dict[str, Any]) -> Dict[str, str]:
        """API key headers oluştur"""
        api_key = auth_config.get('api_key')
        key_name = auth_config.get('key_name', 'X-API-Key')
        location = auth_config.get('location', 'header')

        if not api_key:
            raise ValueError("API key bulunamadı")

        if location == 'header':
            return {key_name: api_key}
        else:
            # Query parameter olarak API key (header'da değil)
            self.logger.warning("API key query parameter olarak gönderilecek")
            return {}

    def _get_basic_auth_headers(self, auth_config: Dict[str, Any]) -> Dict[str, str]:
        """Basic authentication headers oluştur"""
        username = auth_config.get('username')
        password = auth_config.get('password')

        if not username or not password:
            raise ValueError("Basic auth için username ve password gerekli")

        credentials = f"{username}:{password}"
        encoded_credentials = base64.b64encode(credentials.encode()).decode()

        return {'Authorization': f'Basic {encoded_credentials}'}

    def validate_auth_config(self, auth_config: Dict[str, Any]) -> tuple[bool, str]:
        """
        Authentication konfigürasyonunu doğrula

        Args:
            auth_config: Authentication configuration

        Returns:
            Tuple of (is_valid, error_message)
        """
        if not auth_config:
            return True, ""  # Auth opsiyonel

        scheme = auth_config.get('scheme', {})

        if self._is_bearer_token(scheme):
            if not auth_config.get('token'):
                return False, "Bearer token gerekli"
        elif self._is_api_key(scheme):
            if not auth_config.get('api_key'):
                return False, "API key gerekli"
        elif self._is_basic_auth(scheme):
            if not auth_config.get('username') or not auth_config.get('password'):
                return False, "Basic auth için username ve password gerekli"

        return True, ""