"""Upload files to the storage API."""
import logging
import os

logger = logging.getLogger(__name__)

BASE_URL = "https://storage.example.invalid/v1"


def upload(path, transport):
    """POST the file at path through transport and return the HTTP status."""
    with open(path, "rb") as f:
        body = f.read()
    request = {
        "method": "POST",
        "url": f"{BASE_URL}/files",
        "headers": {
            "Authorization": f"Bearer {os.environ['API_TOKEN']}",
            "Content-Type": "application/octet-stream",
        },
        "body": body,
    }
    response = transport.send(request)
    return response["status"]
