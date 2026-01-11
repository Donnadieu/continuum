"""Google OAuth authentication service."""

import json
import secrets
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple
from uuid import UUID

import structlog
from cryptography.fernet import Fernet
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow

from backend.config import Settings

logger = structlog.get_logger()

# Google OAuth scopes mapping
SCOPE_MAP = {
    "gmail": "https://www.googleapis.com/auth/gmail.readonly",
    "calendar": "https://www.googleapis.com/auth/calendar.readonly",
    "contacts": "https://www.googleapis.com/auth/contacts.readonly",
}

# Mapping from scope to source_type
SCOPE_TO_SOURCE_TYPE = {
    "gmail": "google_gmail",
    "calendar": "google_calendar",
    "contacts": "google_contacts",
}


class GoogleAuthService:
    """Service for handling Google OAuth authentication."""

    def __init__(self, settings: Settings):
        """Initialize with application settings."""
        self.client_id = settings.google_client_id
        self.client_secret = settings.google_client_secret
        self.redirect_uri = settings.google_redirect_uri.strip()
        self.frontend_url = settings.frontend_url.strip()
        self._fernet = Fernet(settings.encryption_key.encode())

    def _get_client_config(self) -> Dict:
        """Get OAuth client configuration."""
        return {
            "web": {
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "redirect_uris": [self.redirect_uri],
            }
        }

    def generate_auth_url(
        self,
        user_id: UUID,
        services: List[str],
    ) -> Tuple[str, str]:
        """
        Generate Google OAuth authorization URL.

        Args:
            user_id: The user requesting authorization
            services: List of services to request (gmail, calendar, contacts)

        Returns:
            Tuple of (auth_url, state_token)
        """
        # Build scopes from requested services
        scopes = [SCOPE_MAP[service] for service in services if service in SCOPE_MAP]
        if not scopes:
            raise ValueError("No valid services requested")

        # Always include OpenID scopes - Google returns these anyway
        scopes.extend([
            "openid",
            "https://www.googleapis.com/auth/userinfo.email",
            "https://www.googleapis.com/auth/userinfo.profile",
        ])

        # Create OAuth flow
        flow = Flow.from_client_config(
            self._get_client_config(),
            scopes=scopes,
            redirect_uri=self.redirect_uri,
        )

        # Generate state token with user info (encrypted to protect user_id)
        state_payload = {
            "user_id": str(user_id),
            "services": services,
            "nonce": secrets.token_urlsafe(16),
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        # Encrypt the state payload to prevent information disclosure
        # The encrypted bytes are URL-safe base64 encoded by Fernet
        state = self._fernet.encrypt(json.dumps(state_payload).encode()).decode()

        # Generate authorization URL
        auth_url, _ = flow.authorization_url(
            access_type="offline",
            include_granted_scopes="true",
            state=state,
            prompt="consent",  # Force consent to get refresh token
        )

        logger.info(
            "Generated Google OAuth URL",
            user_id=str(user_id),
            services=services,
        )

        return auth_url, state

    def parse_state(self, state: str) -> Dict:
        """
        Parse and validate OAuth state token.

        Args:
            state: Fernet-encrypted state string

        Returns:
            Decrypted and validated state payload

        Raises:
            ValueError: If state is invalid, tampered with, or expired
        """
        try:
            # Decrypt the state token (Fernet validates integrity and authenticity)
            decrypted = self._fernet.decrypt(state.encode())
            payload = json.loads(decrypted.decode())

            # Validate required fields
            if "user_id" not in payload or "services" not in payload:
                raise ValueError("Invalid state payload")

            # Check state isn't too old (10 minutes max)
            created_at = datetime.fromisoformat(payload["created_at"])
            age = datetime.now(timezone.utc) - created_at
            if age.total_seconds() > 600:  # 10 minutes
                raise ValueError("State token expired")

            return payload

        except (json.JSONDecodeError, KeyError) as e:
            raise ValueError(f"Invalid state token: {e}")
        except ValueError:
            # Re-raise ValueError (including "State token expired" and "Invalid state payload")
            raise
        except Exception as e:
            # Fernet decryption failures (InvalidToken) or other errors
            logger.warning("Failed to decrypt OAuth state token", error=str(e))
            raise ValueError("Invalid or tampered state token")

    def exchange_code(self, code: str, state: str) -> Tuple[Dict, Credentials]:
        """
        Exchange authorization code for OAuth credentials.

        Args:
            code: Authorization code from Google
            state: State token to validate

        Returns:
            Tuple of (state_payload, credentials)
        """
        # Parse and validate state
        state_payload = self.parse_state(state)

        # Get services from state
        services = state_payload["services"]
        scopes = [SCOPE_MAP[service] for service in services if service in SCOPE_MAP]

        # Google always adds openid and profile scopes, so include them to avoid mismatch
        scopes.extend([
            "openid",
            "https://www.googleapis.com/auth/userinfo.email",
            "https://www.googleapis.com/auth/userinfo.profile",
        ])

        # Create flow and exchange code
        flow = Flow.from_client_config(
            self._get_client_config(),
            scopes=scopes,
            redirect_uri=self.redirect_uri,
        )

        flow.fetch_token(code=code)
        credentials = flow.credentials

        logger.info(
            "Exchanged OAuth code for credentials",
            user_id=state_payload["user_id"],
            services=services,
        )

        return state_payload, credentials

    def encrypt_credentials(self, credentials: Credentials) -> bytes:
        """
        Encrypt OAuth credentials for secure storage.

        Args:
            credentials: Google OAuth credentials

        Returns:
            Encrypted credentials as bytes
        """
        creds_data = {
            "token": credentials.token,
            "refresh_token": credentials.refresh_token,
            "token_uri": credentials.token_uri,
            "client_id": credentials.client_id,
            "client_secret": credentials.client_secret,
            "scopes": list(credentials.scopes) if credentials.scopes else [],
        }
        return self._fernet.encrypt(json.dumps(creds_data).encode())

    def decrypt_credentials(self, encrypted: bytes) -> Credentials:
        """
        Decrypt stored OAuth credentials.

        Args:
            encrypted: Encrypted credentials bytes

        Returns:
            Google OAuth credentials object
        """
        creds_data = json.loads(self._fernet.decrypt(encrypted).decode())
        return Credentials(
            token=creds_data["token"],
            refresh_token=creds_data.get("refresh_token"),
            token_uri=creds_data.get("token_uri", "https://oauth2.googleapis.com/token"),
            client_id=creds_data.get("client_id", self.client_id),
            client_secret=creds_data.get("client_secret", self.client_secret),
            scopes=creds_data.get("scopes", []),
        )

    async def revoke_token(self, encrypted_credentials: bytes) -> bool:
        """
        Revoke Google OAuth tokens.

        Args:
            encrypted_credentials: Encrypted credentials bytes

        Returns:
            True if revocation succeeded, False otherwise
        """
        import httpx

        try:
            credentials = self.decrypt_credentials(encrypted_credentials)
            token = credentials.token or credentials.refresh_token

            if not token:
                logger.warning("No token to revoke")
                return False

            async with httpx.AsyncClient() as client:
                response = await client.post(
                    "https://oauth2.googleapis.com/revoke",
                    params={"token": token},
                    headers={"Content-Type": "application/x-www-form-urlencoded"},
                )

                if response.status_code == 200:
                    logger.info("Successfully revoked Google OAuth token")
                    return True
                else:
                    # Token may already be invalid/revoked, which is fine
                    logger.warning(
                        "Token revocation returned non-200",
                        status_code=response.status_code,
                        response=response.text,
                    )
                    return True  # Treat as success - token is no longer valid anyway

        except Exception as e:
            logger.error("Failed to revoke Google token", error=str(e))
            return False

    def get_callback_redirect_url(
        self,
        success: bool,
        services: Optional[List[str]] = None,
        error: Optional[str] = None,
    ) -> str:
        """
        Get the URL to redirect to after OAuth callback.

        Args:
            success: Whether OAuth was successful
            services: List of connected services (on success)
            error: Error message (on failure)

        Returns:
            Frontend URL with query parameters
        """
        if success:
            services_param = ",".join(services) if services else ""
            return f"{self.frontend_url}/onboarding?google_connected=true&services={services_param}"
        else:
            error_encoded = error.replace(" ", "+") if error else "unknown"
            return f"{self.frontend_url}/onboarding?google_connected=false&error={error_encoded}"


def get_google_auth_service(settings: Settings) -> GoogleAuthService:
    """Factory function to create GoogleAuthService."""
    return GoogleAuthService(settings)
