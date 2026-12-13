import os
import tempfile
from typing import Optional

from pydantic import ValidationError

from .access_token import AccessToken


class TokenStoreInterface:
    def get(self) -> AccessToken:
        pass

    def persist(self, token: AccessToken):
        pass

    def remove(self):
        pass


class MemoryTokenStore(TokenStoreInterface):
    token: Optional[AccessToken] = None

    def __init__(self):
        self.token = None

    def get(self) -> AccessToken:
        return self.token

    def persist(self, token: AccessToken):
        self.token = token

    def remove(self):
        self.token = None


class FileTokenStore(TokenStoreInterface):
    def __init__(self, directory: Optional[str] = None, file_name: str = "sdkgen_access_token"):
        self.file = os.path.join(directory or tempfile.gettempdir(), file_name + ".json")

    def get(self) -> Optional[AccessToken]:
        try:
            with open(self.file, "rb") as handle:
                return AccessToken.model_validate_json(handle.read())
        except (FileNotFoundError, ValidationError):
            return None

    def persist(self, token: AccessToken):
        with open(self.file, "w", encoding="utf-8") as handle:
            handle.write(token.model_dump_json(by_alias=True, exclude_none=True))

    def remove(self):
        if os.path.exists(self.file):
            os.remove(self.file)
