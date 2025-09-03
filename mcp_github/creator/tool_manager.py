# creator/tool_manager.py

from typing import Dict, Any, Callable, List, Tuple, Optional, Union

class ToolManager:
    def __init__(self):
        self._available_tools: Dict[str, Callable] = {}
        self._tools_definition: Dict[str, Dict[str, Any]] = {}

    def register_tool(self, name: str, function: Callable, definition: Dict[str, Any]):
        """Yeni bir dinamik araç kaydeder."""
        self._available_tools[name] = function
        self._tools_definition[name] = definition
        print(f"[TOOL MANAGER] Yeni araç kaydedildi: {name}")

    def get_tool(self, name: str) -> Tuple[Optional[Callable], Optional[Dict[str, Any]]]:
        """Belirli bir aracı getirir."""
        return self._available_tools.get(name), self._tools_definition.get(name)

    def get_all_tools(self) -> Tuple[Dict[str, Callable], List[Dict[str, Any]]]:
        """Tüm dinamik araçları ve tanımlarını döndürür."""
        return self._available_tools, list(self._tools_definition.values())

# Tüm projenin kullanacağı tek bir 'tool_manager' nesnesi
tool_manager = ToolManager()