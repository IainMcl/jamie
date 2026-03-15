"""Tests for the adapter registry."""

from __future__ import annotations

import pytest

from jamie.registry import AdapterRegistry


@pytest.fixture(autouse=True)
def clean_registry():
    AdapterRegistry.reset()
    yield
    AdapterRegistry.reset()


def test_register_and_get():
    @AdapterRegistry.register("test_category", "test_adapter")
    class TestAdapter:
        def __init__(self, config):
            self.config = config

    cls = AdapterRegistry.get_class("test_category", "test_adapter")
    assert cls is TestAdapter


def test_get_missing():
    assert AdapterRegistry.get_class("nope", "nope") is None


def test_instantiate():
    @AdapterRegistry.register("testing", "dummy")
    class DummyAdapter:
        def __init__(self, config):
            self.value = config["value"]

    instance = AdapterRegistry.instantiate("testing", "dummy", {"value": 42})
    assert instance.value == 42


def test_instantiate_missing():
    with pytest.raises(ValueError, match="No adapter registered"):
        AdapterRegistry.instantiate("missing", "nothing", {})


def test_instantiate_from_config():
    @AdapterRegistry.register("cat", "alpha")
    class Alpha:
        def __init__(self, config):
            self.name = config["adapter"]

    @AdapterRegistry.register("cat", "beta")
    class Beta:
        def __init__(self, config):
            self.name = config["adapter"]

    entries = [
        {"adapter": "alpha", "extra": 1},
        {"adapter": "beta", "extra": 2},
    ]
    instances = AdapterRegistry.instantiate_from_config("cat", entries)
    assert len(instances) == 2
    assert instances[0].name == "alpha"
    assert instances[1].name == "beta"


def test_get_all_for_category():
    @AdapterRegistry.register("group", "one")
    class One:
        pass

    @AdapterRegistry.register("group", "two")
    class Two:
        pass

    all_adapters = AdapterRegistry.get_all_for_category("group")
    assert set(all_adapters.keys()) == {"one", "two"}
