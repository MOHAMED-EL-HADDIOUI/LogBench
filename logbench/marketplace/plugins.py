"""Plugin marketplace — register, discover, and load custom evaluators, metrics, and connectors."""

from __future__ import annotations

import importlib
import json
import logging
import re
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

_ALLOWED_MODULE_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*\Z")


class PluginMetadata:
    """Metadata for a registered plugin."""

    def __init__(
        self,
        name: str,
        version: str,
        plugin_type: str,  # evaluator, metric, connector, policy
        author: str = "",
        description: str = "",
        entry_point: str = "",
        config_schema: dict[str, Any] | None = None,
        tags: list[str] | None = None,
    ) -> None:
        self.name = name
        self.version = version
        self.plugin_type = plugin_type
        self.author = author
        self.description = description
        self.entry_point = entry_point
        self.config_schema = config_schema or {}
        self.tags = tags or []

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name, "version": self.version, "type": self.plugin_type,
            "author": self.author, "description": self.description,
            "entry_point": self.entry_point, "config_schema": self.config_schema,
            "tags": self.tags,
        }


class PluginRegistry:
    """Registry for custom plugins — evaluators, metrics, connectors, policies."""

    def __init__(
        self,
        storage_path: str = "marketplace",
        allowed_prefixes: tuple[str, ...] = ("logbench",),
    ) -> None:
        self.path = Path(storage_path)
        self.path.mkdir(parents=True, exist_ok=True)
        self.allowed_prefixes = allowed_prefixes
        self._plugins: dict[str, PluginMetadata] = {}
        self._loaded: dict[str, Any] = {}
        self._load()

    def _load(self) -> None:
        index = self.path / "plugins.json"
        if index.exists():
            data = json.loads(index.read_text())
            for p in data:
                meta = PluginMetadata(**{k: v for k, v in p.items() if k != "type"})
                meta.plugin_type = p.get("type", "evaluator")
                self._plugins[meta.name] = meta

    def _save(self) -> None:
        (self.path / "plugins.json").write_text(
            json.dumps([p.to_dict() for p in self._plugins.values()], indent=2)
        )

    def register(
        self,
        name: str,
        version: str,
        plugin_type: str,
        author: str = "",
        description: str = "",
        entry_point: str = "",
        config_schema: dict[str, Any] | None = None,
        tags: list[str] | None = None,
    ) -> PluginMetadata:
        """Register a new plugin."""
        meta = PluginMetadata(name, version, plugin_type, author, description, entry_point, config_schema, tags)
        self._plugins[name] = meta
        self._save()
        logger.info("Registered plugin: %s v%s (%s)", name, version, plugin_type)
        return meta

    def get(self, name: str) -> PluginMetadata | None:
        return self._plugins.get(name)

    def list_plugins(
        self,
        plugin_type: str | None = None,
        tag: str | None = None,
    ) -> list[PluginMetadata]:
        results = list(self._plugins.values())
        if plugin_type:
            results = [p for p in results if p.plugin_type == plugin_type]
        if tag:
            results = [p for p in results if tag in p.tags]
        return results

    def load_plugin(self, name: str, config: dict[str, Any] | None = None) -> Any:
        """Load a plugin by entry point."""
        if name in self._loaded:
            return self._loaded[name]

        meta = self._plugins.get(name)
        if not meta:
            raise ValueError(f"Plugin {name} not found")

        if not meta.entry_point:
            raise ValueError(f"Plugin {name} has no entry point")

        try:
            module_path, class_name = meta.entry_point.rsplit(".", 1)
            if not _ALLOWED_MODULE_RE.fullmatch(module_path):
                raise ImportError(f"Plugin {name} has an invalid entry point: {meta.entry_point}")
            if not any(module_path.startswith(prefix) for prefix in self.allowed_prefixes):
                raise ImportError(
                    f"Plugin {name} entry point {meta.entry_point} is not in the allowed "
                    f"namespaces: {', '.join(self.allowed_prefixes)}"
                )
            # nosemgrep: python.lang.security.audit.non-literal-import, python.lang.security.audit.non-literal-import.non-literal-import -- module path validated against an explicit namespace allowlist (see allowed_prefixes) and a strict dotted-name pattern above
            module = importlib.import_module(module_path)
            cls = getattr(module, class_name)
            instance = cls(**(config or {}))
            self._loaded[name] = instance
            return instance
        except (ImportError, AttributeError) as e:
            raise ImportError(f"Failed to load plugin {name}: {e}") from e

    def uninstall(self, name: str) -> bool:
        if name in self._plugins:
            del self._plugins[name]
            self._loaded.pop(name, None)
            self._save()
            return True
        return False

    def get_marketplace(self) -> dict[str, Any]:
        """Get marketplace overview."""
        types = {}
        for p in self._plugins.values():
            types.setdefault(p.plugin_type, []).append(p.name)

        return {
            "total_plugins": len(self._plugins),
            "by_type": {t: len(names) for t, names in types.items()},
            "plugins": [p.to_dict() for p in self._plugins.values()],
        }
