"""Constants for the Orion Sleep API client."""

from __future__ import annotations

API_BASE_URL = "https://api.orionsleep.com"
API_VERSION = "v1"

OAUTH_AUTHORIZE_URL = "https://app.orionsleep.com/oauth/authorize"
OAUTH_TOKEN_URL = "https://auth.orionsleep.com/oauth/token"
OAUTH_METADATA_URL = "https://auth.orionsleep.com/.well-known/oauth-authorization-server"
OAUTH_SCOPE = "orion:api"

DEFAULT_TIMEOUT = 15.0
