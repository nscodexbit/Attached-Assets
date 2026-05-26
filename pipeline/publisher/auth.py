import json
import os
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from ..utils.logger import get_logger

logger = get_logger(__name__)

SCOPES = ["https://www.googleapis.com/auth/blogger"]


def get_credentials(client_id: str, client_secret: str, token_file: str) -> Credentials:
    creds = None

    if os.path.exists(token_file):
        try:
            creds = Credentials.from_authorized_user_file(token_file, SCOPES)
            logger.info("Loaded existing OAuth token", token_file=token_file)
        except Exception as e:
            logger.warning("Failed to load token file", error=str(e))
            creds = None

    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            _save_token(creds, token_file)
            logger.info("Token refreshed successfully")
            return creds
        except Exception as e:
            logger.warning("Token refresh failed", error=str(e))
            creds = None

    if not creds or not creds.valid:
        client_config = {
            "installed": {
                "client_id": client_id,
                "client_secret": client_secret,
                "redirect_uris": ["urn:ietf:wg:oauth:2.0:oob", "http://localhost"],
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
            }
        }
        flow = InstalledAppFlow.from_client_config(client_config, SCOPES)
        creds = flow.run_local_server(port=0, open_browser=True)
        _save_token(creds, token_file)
        logger.info("OAuth flow completed, token saved")

    return creds


def _save_token(creds: Credentials, token_file: str) -> None:
    os.makedirs(os.path.dirname(token_file) if os.path.dirname(token_file) else ".", exist_ok=True)
    with open(token_file, "w") as f:
        f.write(creds.to_json())
