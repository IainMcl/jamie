"""Adapter registry: discovers and loads adapters based on config."""

from __future__ import annotations

import importlib
import logging
import pkgutil
from typing import Any

logger = logging.getLogger(__name__)


class AdapterRegistry:
    """Central registry for all adapter implementations.

    Adapters self-register using the @register decorator.
    The registry instantiates adapters based on config at runtime.
    """

    _adapters: dict[str, dict[str, type]] = {}  # category -> name -> class

    @classmethod
    def register(cls, category: str, name: str):
        """Decorator to register an adapter class.

        Usage:
            @AdapterRegistry.register("monitoring", "sentry")
            class SentryAdapter(MonitoringAdapter):
                ...
        """
        def wrapper(adapter_cls: type) -> type:
            cls._adapters.setdefault(category, {})[name] = adapter_cls
            logger.debug("Registered adapter: %s/%s -> %s", category, name, adapter_cls.__name__)
            return adapter_cls
        return wrapper

    @classmethod
    def get_class(cls, category: str, name: str) -> type | None:
        """Return the adapter class for a category/name pair."""
        return cls._adapters.get(category, {}).get(name)

    @classmethod
    def get_all_for_category(cls, category: str) -> dict[str, type]:
        """Return all registered adapters for a category."""
        return dict(cls._adapters.get(category, {}))

    @classmethod
    def instantiate(cls, category: str, name: str, config: dict[str, Any]) -> Any:
        """Create an adapter instance from config."""
        adapter_cls = cls.get_class(category, name)
        if adapter_cls is None:
            raise ValueError(
                f"No adapter registered for {category}/{name}. "
                f"Available: {list(cls._adapters.get(category, {}).keys())}"
            )
        return adapter_cls(config)

    @classmethod
    def instantiate_from_config(
        cls, category: str, config_entries: list[dict[str, Any]]
    ) -> list[Any]:
        """Instantiate all configured adapters for a category.

        Each entry must have an 'adapter' key naming the adapter.
        """
        instances = []
        for entry in config_entries:
            adapter_name = entry.get("adapter")
            if not adapter_name:
                logger.warning("Skipping config entry without 'adapter' key: %s", entry)
                continue
            try:
                instance = cls.instantiate(category, adapter_name, entry)
                instances.append(instance)
            except Exception:
                logger.exception("Failed to instantiate %s/%s", category, adapter_name)
        return instances

    @classmethod
    def discover_adapters(cls) -> None:
        """Import all adapter modules to trigger registration.

        Walks jamie.adapters.* subpackages.
        """
        import jamie.adapters as adapters_pkg

        for _importer, modname, _ispkg in pkgutil.walk_packages(
            adapters_pkg.__path__,
            prefix="jamie.adapters.",
        ):
            if modname.endswith(".base"):
                continue  # skip ABC modules
            try:
                importlib.import_module(modname)
            except Exception:
                logger.exception("Failed to import adapter module: %s", modname)

    @classmethod
    def reset(cls) -> None:
        """Clear all registrations (for testing)."""
        cls._adapters.clear()
