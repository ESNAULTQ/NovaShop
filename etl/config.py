from dataclasses import dataclass
import os
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    root: Path
    oltp_host: str
    oltp_port: int
    oltp_db: str
    oltp_user: str
    oltp_password: str

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            root=Path(os.getenv("NOVASHOP_ROOT", Path.cwd())).resolve(),
            oltp_host=os.getenv("OLTP_HOST", "localhost"),
            oltp_port=int(os.getenv("OLTP_PORT", "55432")),
            oltp_db=os.getenv("OLTP_DB", "novashop_oltp"),
            oltp_user=os.getenv("OLTP_USER", "novashop_admin"),
            oltp_password=os.environ["OLTP_PASSWORD"],
        )

    @property
    def connection_kwargs(self) -> dict[str, object]:
        return {
            "host": self.oltp_host,
            "port": self.oltp_port,
            "dbname": self.oltp_db,
            "user": self.oltp_user,
            "password": self.oltp_password,
        }

