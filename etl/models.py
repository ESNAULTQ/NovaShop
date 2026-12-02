from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class TransformResult:
    valid: pd.DataFrame
    rejects: pd.DataFrame
    lines_read: int
    duplicates_removed: int = 0


@dataclass(frozen=True)
class LoadStats:
    inserted: int = 0
    updated: int = 0
    ignored: int = 0

    @property
    def loaded(self) -> int:
        return self.inserted + self.updated

