from dataclasses import dataclass
from requests import Response
from typing import Optional

@dataclass
class HTTPRequestResponse:
    """
    Generic HTTP request response handler with in built validator
    """
    OK: bool
    response: Optional[Response] = None
    content: Optional[str] = None
    data: dict | list | None = None

    def __post_init__(self):
        if self.OK:
            if self.response is None:
                raise ValueError("Successful requests must have a response")

            if self.content is not None:
                raise ValueError("Successful requests cannot contain error content")

            if self.data is None:
                raise ValueError("Successful requests must contain data")

        else:
            if self.response is not None:
                raise ValueError("Failed requests cannot contain a response")

            if not self.content:
                raise ValueError("Failed requests must contain error content")