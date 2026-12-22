import logging
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

import yaml


LOGGER = logging.getLogger(__name__)


class Config:
    CONFIG = None
    CONFIG_PATHS = [
        Path(__file__).parents[3] / "config" / "argus_web.yaml",
        Path("argus_web.yaml"),
        Path("../config/argus_web.yaml"),

    ]

    @classmethod
    def locate_argus_web_config(cls) -> Path:
        for config in cls.CONFIG_PATHS:
            if config.exists():
                return config
            else:
                LOGGER.debug("Tried %s as config, not found.", config)

        raise Exception("Failed to locate web application config file!")

    @classmethod
    def load_yaml_config(cls) -> dict:
        if cls.CONFIG:
            return cls.CONFIG
        path = cls.locate_argus_web_config()
        with open(path, "rt", encoding="utf-8") as file:
            config = yaml.safe_load(file)

        cls.CONFIG = config
        return config

    @classmethod
    def get(cls, key: str, default: Any = None) -> Any:
        """Read a single setting, mirroring ``dict.get`` semantics.

        This is the application-wide replacement for the old
        ``current_app.config.get(...)``: the configuration is process-wide and
        immutable for the lifetime of a request, so it needs no request or
        application context to be reachable.
        """
        return cls.load_yaml_config().get(key, default)

    @classmethod
    def require(cls, key: str) -> Any:
        """Read a setting that the application cannot run without.

        Raises ``KeyError`` when it is missing, the way ``current_app.config[key]``
        used to.
        """
        return cls.load_yaml_config()[key]

    @classmethod
    def update(cls, overrides: dict) -> dict:
        """Merge ``overrides`` into the loaded configuration."""
        config = cls.load_yaml_config()
        config.update(overrides)
        return config

    @classmethod
    def as_dict(cls) -> dict:
        """The whole configuration, for the components that take a mapping."""
        return cls.load_yaml_config()


class _ConfigView(Mapping):
    """Read-only mapping view of the configuration, resolved on every lookup.

    Templates receive this rather than a snapshot so that a configuration
    override applied after import time (as the test suite does) is visible.
    """

    def __getitem__(self, key: str) -> Any:
        return Config.load_yaml_config()[key]

    def __iter__(self) -> Iterator[str]:
        return iter(Config.load_yaml_config())

    def __len__(self) -> int:
        return len(Config.load_yaml_config())

    def __repr__(self) -> str:
        return f"<ConfigView keys={sorted(Config.load_yaml_config())}>"


CONFIG_VIEW = _ConfigView()
