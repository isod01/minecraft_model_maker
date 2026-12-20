"""Shared settings, including the block-per-tile scale dial."""
from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Config:
    scale: int = 1
    edition: str = "java"

    @classmethod
    def load(cls, path: str | Path | None) -> "Config":
        cfg = cls()
        if path:
            with open(path, "rb") as fh:
                data = tomllib.load(fh).get("minecraft", {})
            cfg.scale = int(data.get("scale", cfg.scale))
            cfg.edition = str(data.get("edition", cfg.edition))
        cfg.validate()
        return cfg

    def validate(self) -> None:
        if not 1 <= self.scale <= 16:
            raise ValueError(f"scale must be between 1 and 16, got {self.scale}")
        if self.edition != "java":
            raise ValueError(f"only edition = 'java' is supported for now, got {self.edition!r}")
