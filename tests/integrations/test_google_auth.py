"""Tests for Google OAuth authentication service."""

import json
import time
from datetime import datetime, timezone, timedelta
from unittest.mock import MagicMock, patch
from uuid import UUID, uuid4

import pytest
from cryptography.fernet import Fernet

from backend.config import Settings
from backend.integrations.google.auth import (
    GoogleAuthService,
    SCOPE_MAP,
    SCOPE_TO_SOURCE_TYPE,
    get_google_auth_service,
)


# Generate a valid Fernet key for testing
TEST_ENCRYPTION_KEY = Fernet.generate_key().decode()


class TestGoogleAuthService:
    """Tests for GoogleAuthService."""

    @pytest.fixture
    def settings(self) -> Settings:
        """Create test settings with valid encryption key."""
        return Settings(
            app_env="test",
            google_client_id="test-client-id.apps.googleusercontent.com",
            google_client_secret="test-client-secret",
            google_redirect_uri="http://localhost:8000/api/v1/integrations/google/callback",
            frontend_url="http://localhost:5000",
            encryption_key=TEST_ENCRYPTION_KEY,
            supabase_url="https://test.supabase.co",
            supabase_anon_key="test-anon-key",
            supabase_service_role_key="test-service-key",
        )

    @pytest.fixture
    def auth_service(self, settings: Settings) -> GoogleAuthService:
        """Create GoogleAuthService instance."""
        return GoogleAuthService(settings)

    @pytest.fixture
    def user_id(self) -> UUID:
        """Create a test user ID."""
        return uuid4()


class TestGenerateAuthUrl(TestGoogleAuthService):
    """Tests for generate_auth_url method."""

    def test_generates_valid_auth_url(self, auth_service: GoogleAuthService, user_id: UUID):
        """Test that generate_auth_url returns a valid Google OAuth URL."""
        with patch("backend.integrations.google.auth.Flow") as MockFlow:
            mock_flow = MagicMock()
            mock_flow.authorization_url.return_value = (
                "https://accounts.google.com/o/oauth2/auth?...",
                None,
            )
            MockFlow.from_client_config.return_value = mock_flow

            auth_url, state = auth_service.generate_auth_url(user_id, ["gmail"])

            assert auth_url.startswith("https://accounts.google.com")
            assert state is not None
            assert len(state) > 0

    def test_includes_correct_scopes_for_gmail(self, auth_service: GoogleAuthService, user_id: UUID):
        """Test that Gmail scope is included when requesting Gmail access."""
        with patch("backend.integrations.google.auth.Flow") as MockFlow:
            mock_flow = MagicMock()
            mock_flow.authorization_url.return_value = ("https://...", None)
            MockFlow.from_client_config.return_value = mock_flow

            auth_service.generate_auth_url(user_id, ["gmail"])

            # Check that Flow was called with Gmail scope
            call_args = MockFlow.from_client_config.call_args
            scopes = call_args[1]["scopes"]
            assert SCOPE_MAP["gmail"] in scopes

    def test_includes_correct_scopes_for_calendar(self, auth_service: GoogleAuthService, user_id: UUID):
        """Test that Calendar scope is included when requesting Calendar access."""
        with patch("backend.integrations.google.auth.Flow") as MockFlow:
            mock_flow = MagicMock()
            mock_flow.authorization_url.return_value = ("https://...", None)
            MockFlow.from_client_config.return_value = mock_flow

            auth_service.generate_auth_url(user_id, ["calendar"])

            call_args = MockFlow.from_client_config.call_args
            scopes = call_args[1]["scopes"]
            assert SCOPE_MAP["calendar"] in scopes

    def test_includes_correct_scopes_for_contacts(self, auth_service: GoogleAuthService, user_id: UUID):
        """Test that Contacts scope is included when requesting Contacts access."""
        with patch("backend.integrations.google.auth.Flow") as MockFlow:
            mock_flow = MagicMock()
            mock_flow.authorization_url.return_value = ("https://...", None)
            MockFlow.from_client_config.return_value = mock_flow

            auth_service.generate_auth_url(user_id, ["contacts"])

            call_args = MockFlow.from_client_config.call_args
            scopes = call_args[1]["scopes"]
            assert SCOPE_MAP["contacts"] in scopes

    def test_includes_multiple_scopes(self, auth_service: GoogleAuthService, user_id: UUID):
        """Test that multiple services result in multiple scopes."""
        with patch("backend.integrations.google.auth.Flow") as MockFlow:
            mock_flow = MagicMock()
            mock_flow.authorization_url.return_value = ("https://...", None)
            MockFlow.from_client_config.return_value = mock_flow

            auth_service.generate_auth_url(user_id, ["gmail", "calendar", "contacts"])

            call_args = MockFlow.from_client_config.call_args
            scopes = call_args[1]["scopes"]
            assert SCOPE_MAP["gmail"] in scopes
            assert SCOPE_MAP["calendar"] in scopes
            assert SCOPE_MAP["contacts"] in scopes

    def test_includes_openid_scopes(self, auth_service: GoogleAuthService, user_id: UUID):
        """Test that OpenID scopes are always included."""
        with patch("backend.integrations.google.auth.Flow") as MockFlow:
            mock_flow = MagicMock()
            mock_flow.authorization_url.return_value = ("https://...", None)
            MockFlow.from_client_config.return_value = mock_flow

            auth_service.generate_auth_url(user_id, ["gmail"])

            call_args = MockFlow.from_client_config.call_args
            scopes = call_args[1]["scopes"]
            assert "openid" in scopes
            assert "https://www.googleapis.com/auth/userinfo.email" in scopes
            assert "https://www.googleapis.com/auth/userinfo.profile" in scopes

    def test_raises_error_for_no_valid_services(self, auth_service: GoogleAuthService, user_id: UUID):
        """Test that ValueError is raised when no valid services are requested."""
        with pytest.raises(ValueError, match="No valid services requested"):
            auth_service.generate_auth_url(user_id, [])

    def test_raises_error_for_invalid_services(self, auth_service: GoogleAuthService, user_id: UUID):
        """Test that ValueError is raised for unknown services."""
        with pytest.raises(ValueError, match="No valid services requested"):
            auth_service.generate_auth_url(user_id, ["invalid_service"])

    def test_ignores_invalid_services_with_valid_ones(self, auth_service: GoogleAuthService, user_id: UUID):
        """Test that invalid services are ignored when valid ones are present."""
        with patch("backend.integrations.google.auth.Flow") as MockFlow:
            mock_flow = MagicMock()
            mock_flow.authorization_url.return_value = ("https://...", None)
            MockFlow.from_client_config.return_value = mock_flow

            # Should not raise, as "gmail" is valid
            auth_url, state = auth_service.generate_auth_url(
                user_id, ["invalid", "gmail", "also_invalid"]
            )

            assert auth_url is not None

    def test_state_token_is_encrypted(self, auth_service: GoogleAuthService, user_id: UUID):
        """Test that the state token is encrypted with Fernet."""
        with patch("backend.integrations.google.auth.Flow") as MockFlow:
            mock_flow = MagicMock()
            mock_flow.authorization_url.return_value = ("https://...", None)
            MockFlow.from_client_config.return_value = mock_flow

            _, state = auth_service.generate_auth_url(user_id, ["gmail"])

            # State should be decryptable by the same service
            payload = auth_service.parse_state(state)
            assert payload["user_id"] == str(user_id)
            assert payload["services"] == ["gmail"]

    def test_requests_offline_access(self, auth_service: GoogleAuthService, user_id: UUID):
        """Test that offline access is requested for refresh tokens."""
        with patch("backend.integrations.google.auth.Flow") as MockFlow:
            mock_flow = MagicMock()
            mock_flow.authorization_url.return_value = ("https://...", None)
            MockFlow.from_client_config.return_value = mock_flow

            auth_service.generate_auth_url(user_id, ["gmail"])

            call_kwargs = mock_flow.authorization_url.call_args[1]
            assert call_kwargs["access_type"] == "offline"
            assert call_kwargs["prompt"] == "consent"


class TestParseState(TestGoogleAuthService):
    """Tests for parse_state method (state token encryption/decryption)."""

    def test_parses_valid_state_token(self, auth_service: GoogleAuthService, user_id: UUID):
        """Test parsing a valid, freshly generated state token."""
        # Generate a state token
        state_payload = {
            "user_id": str(user_id),
            "services": ["gmail", "calendar"],
            "nonce": "random123",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        encrypted_state = auth_service._fernet.encrypt(
            json.dumps(state_payload).encode()
        ).decode()

        # Parse it
        parsed = auth_service.parse_state(encrypted_state)

        assert parsed["user_id"] == str(user_id)
        assert parsed["services"] == ["gmail", "calendar"]

    def test_rejects_tampered_state_token(self, auth_service: GoogleAuthService):
        """Test that tampered state tokens are rejected."""
        # Create a valid token
        state_payload = {
            "user_id": str(uuid4()),
            "services": ["gmail"],
            "nonce": "random123",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        encrypted_state = auth_service._fernet.encrypt(
            json.dumps(state_payload).encode()
        ).decode()

        # Tamper with it
        tampered_state = encrypted_state[:-5] + "XXXXX"

        with pytest.raises(ValueError, match="Invalid or tampered state token"):
            auth_service.parse_state(tampered_state)

    def test_rejects_expired_state_token(self, auth_service: GoogleAuthService, user_id: UUID):
        """Test that expired state tokens (>10 minutes) are rejected."""
        # Create a token that was created 15 minutes ago
        old_time = datetime.now(timezone.utc) - timedelta(minutes=15)
        state_payload = {
            "user_id": str(user_id),
            "services": ["gmail"],
            "nonce": "random123",
            "created_at": old_time.isoformat(),
        }
        encrypted_state = auth_service._fernet.encrypt(
            json.dumps(state_payload).encode()
        ).decode()

        with pytest.raises(ValueError, match="State token expired"):
            auth_service.parse_state(encrypted_state)

    def test_accepts_state_token_within_10_minutes(self, auth_service: GoogleAuthService, user_id: UUID):
        """Test that state tokens within 10 minutes are accepted."""
        # Create a token that was created 5 minutes ago
        recent_time = datetime.now(timezone.utc) - timedelta(minutes=5)
        state_payload = {
            "user_id": str(user_id),
            "services": ["gmail"],
            "nonce": "random123",
            "created_at": recent_time.isoformat(),
        }
        encrypted_state = auth_service._fernet.encrypt(
            json.dumps(state_payload).encode()
        ).decode()

        # Should not raise
        parsed = auth_service.parse_state(encrypted_state)
        assert parsed["user_id"] == str(user_id)

    def test_rejects_state_missing_user_id(self, auth_service: GoogleAuthService):
        """Test that state tokens without user_id are rejected."""
        state_payload = {
            "services": ["gmail"],
            "nonce": "random123",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        encrypted_state = auth_service._fernet.encrypt(
            json.dumps(state_payload).encode()
        ).decode()

        with pytest.raises(ValueError, match="Invalid state payload"):
            auth_service.parse_state(encrypted_state)

    def test_rejects_state_missing_services(self, auth_service: GoogleAuthService, user_id: UUID):
        """Test that state tokens without services are rejected."""
        state_payload = {
            "user_id": str(user_id),
            "nonce": "random123",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        encrypted_state = auth_service._fernet.encrypt(
            json.dumps(state_payload).encode()
        ).decode()

        with pytest.raises(ValueError, match="Invalid state payload"):
            auth_service.parse_state(encrypted_state)

    def test_rejects_invalid_json_state(self, auth_service: GoogleAuthService):
        """Test that state tokens with invalid JSON are rejected."""
        invalid_json = "not valid json at all"
        encrypted_state = auth_service._fernet.encrypt(invalid_json.encode()).decode()

        with pytest.raises(ValueError, match="Invalid state token"):
            auth_service.parse_state(encrypted_state)

    def test_rejects_completely_invalid_state(self, auth_service: GoogleAuthService):
        """Test that completely invalid state strings are rejected."""
        with pytest.raises(ValueError, match="Invalid or tampered state token"):
            auth_service.parse_state("not-even-base64")

    def test_different_encryption_key_rejects_state(self, settings: Settings, user_id: UUID):
        """Test that state encrypted with different key is rejected."""
        # Create service with original key
        service1 = GoogleAuthService(settings)

        # Create state with service1
        state_payload = {
            "user_id": str(user_id),
            "services": ["gmail"],
            "nonce": "random123",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        encrypted_state = service1._fernet.encrypt(
            json.dumps(state_payload).encode()
        ).decode()

        # Create service with different key
        settings2 = Settings(
            app_env="test",
            google_client_id="test-client-id",
            google_client_secret="test-client-secret",
            encryption_key=Fernet.generate_key().decode(),  # Different key
            supabase_url="https://test.supabase.co",
            supabase_anon_key="test-anon-key",
            supabase_service_role_key="test-service-key",
        )
        service2 = GoogleAuthService(settings2)

        # Service2 should not be able to decrypt state from service1
        with pytest.raises(ValueError, match="Invalid or tampered state token"):
            service2.parse_state(encrypted_state)


class TestExchangeCode(TestGoogleAuthService):
    """Tests for exchange_code method (OAuth callback handling)."""

    def test_exchanges_code_successfully(self, auth_service: GoogleAuthService, user_id: UUID):
        """Test successful code exchange."""
        # Create a valid state token
        state_payload = {
            "user_id": str(user_id),
            "services": ["gmail"],
            "nonce": "random123",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        state = auth_service._fernet.encrypt(json.dumps(state_payload).encode()).decode()

        with patch("backend.integrations.google.auth.Flow") as MockFlow:
            mock_flow = MagicMock()
            mock_credentials = MagicMock()
            mock_credentials.token = "access_token"
            mock_credentials.refresh_token = "refresh_token"
            mock_credentials.token_uri = "https://oauth2.googleapis.com/token"
            mock_credentials.client_id = "client_id"
            mock_credentials.client_secret = "client_secret"
            mock_credentials.scopes = ["openid", SCOPE_MAP["gmail"]]
            mock_flow.credentials = mock_credentials
            MockFlow.from_client_config.return_value = mock_flow

            payload, credentials = auth_service.exchange_code("auth_code_123", state)

            assert payload["user_id"] == str(user_id)
            assert payload["services"] == ["gmail"]
            assert credentials.token == "access_token"
            mock_flow.fetch_token.assert_called_once_with(code="auth_code_123")

    def test_rejects_invalid_state_during_exchange(self, auth_service: GoogleAuthService):
        """Test that invalid state during code exchange is rejected."""
        with pytest.raises(ValueError):
            auth_service.exchange_code("auth_code_123", "invalid_state")

    def test_rejects_expired_state_during_exchange(self, auth_service: GoogleAuthService, user_id: UUID):
        """Test that expired state during code exchange is rejected."""
        old_time = datetime.now(timezone.utc) - timedelta(minutes=15)
        state_payload = {
            "user_id": str(user_id),
            "services": ["gmail"],
            "nonce": "random123",
            "created_at": old_time.isoformat(),
        }
        state = auth_service._fernet.encrypt(json.dumps(state_payload).encode()).decode()

        with pytest.raises(ValueError, match="State token expired"):
            auth_service.exchange_code("auth_code_123", state)


class TestCredentialEncryption(TestGoogleAuthService):
    """Tests for credential encryption/decryption."""

    def test_encrypts_and_decrypts_credentials(self, auth_service: GoogleAuthService):
        """Test round-trip encryption and decryption of credentials."""
        mock_credentials = MagicMock()
        mock_credentials.token = "access_token_123"
        mock_credentials.refresh_token = "refresh_token_456"
        mock_credentials.token_uri = "https://oauth2.googleapis.com/token"
        mock_credentials.client_id = "client_id"
        mock_credentials.client_secret = "client_secret"
        mock_credentials.scopes = ["openid", "email", SCOPE_MAP["gmail"]]

        # Encrypt
        encrypted = auth_service.encrypt_credentials(mock_credentials)
        assert isinstance(encrypted, bytes)

        # Decrypt
        decrypted = auth_service.decrypt_credentials(encrypted)
        assert decrypted.token == "access_token_123"
        assert decrypted.refresh_token == "refresh_token_456"
        assert SCOPE_MAP["gmail"] in decrypted.scopes

    def test_decrypts_credentials_without_optional_fields(self, auth_service: GoogleAuthService):
        """Test decryption when some optional fields are missing."""
        # Encrypt minimal credentials data
        creds_data = {
            "token": "access_token",
            "refresh_token": None,
            "scopes": [],
        }
        encrypted = auth_service._fernet.encrypt(json.dumps(creds_data).encode())

        decrypted = auth_service.decrypt_credentials(encrypted)
        assert decrypted.token == "access_token"
        assert decrypted.refresh_token is None
        # Should use defaults
        assert decrypted.token_uri == "https://oauth2.googleapis.com/token"

    def test_encrypted_credentials_are_not_readable_plaintext(self, auth_service: GoogleAuthService):
        """Test that encrypted credentials don't contain plaintext tokens."""
        mock_credentials = MagicMock()
        mock_credentials.token = "super_secret_access_token"
        mock_credentials.refresh_token = "super_secret_refresh_token"
        mock_credentials.token_uri = "https://oauth2.googleapis.com/token"
        mock_credentials.client_id = "client_id"
        mock_credentials.client_secret = "client_secret"
        mock_credentials.scopes = []

        encrypted = auth_service.encrypt_credentials(mock_credentials)

        # Ensure secrets are not visible in the encrypted output
        assert b"super_secret_access_token" not in encrypted
        assert b"super_secret_refresh_token" not in encrypted


class TestCallbackRedirectUrl(TestGoogleAuthService):
    """Tests for get_callback_redirect_url method."""

    def test_success_redirect_url(self, auth_service: GoogleAuthService):
        """Test redirect URL on successful OAuth."""
        url = auth_service.get_callback_redirect_url(
            success=True,
            services=["gmail", "calendar"],
        )

        assert url.startswith("http://localhost:5000/onboarding")
        assert "google_connected=true" in url
        assert "services=gmail,calendar" in url

    def test_success_redirect_url_single_service(self, auth_service: GoogleAuthService):
        """Test redirect URL with single service."""
        url = auth_service.get_callback_redirect_url(
            success=True,
            services=["gmail"],
        )

        assert "google_connected=true" in url
        assert "services=gmail" in url

    def test_success_redirect_url_empty_services(self, auth_service: GoogleAuthService):
        """Test redirect URL with no services (edge case)."""
        url = auth_service.get_callback_redirect_url(
            success=True,
            services=[],
        )

        assert "google_connected=true" in url
        assert "services=" in url

    def test_failure_redirect_url(self, auth_service: GoogleAuthService):
        """Test redirect URL on failed OAuth."""
        url = auth_service.get_callback_redirect_url(
            success=False,
            error="Access denied by user",
        )

        assert url.startswith("http://localhost:5000/onboarding")
        assert "google_connected=false" in url
        assert "error=Access+denied+by+user" in url

    def test_failure_redirect_url_no_error_message(self, auth_service: GoogleAuthService):
        """Test redirect URL on failure without error message."""
        url = auth_service.get_callback_redirect_url(
            success=False,
        )

        assert "google_connected=false" in url
        assert "error=unknown" in url


class TestGetGoogleAuthService:
    """Tests for get_google_auth_service factory function."""

    def test_creates_service_instance(self):
        """Test that factory creates GoogleAuthService instance."""
        settings = Settings(
            app_env="test",
            google_client_id="test-client-id",
            google_client_secret="test-client-secret",
            encryption_key=TEST_ENCRYPTION_KEY,
            supabase_url="https://test.supabase.co",
            supabase_anon_key="test-anon-key",
            supabase_service_role_key="test-service-key",
        )

        service = get_google_auth_service(settings)

        assert isinstance(service, GoogleAuthService)
        assert service.client_id == "test-client-id"
        assert service.client_secret == "test-client-secret"


class TestScopeConstants:
    """Tests for scope mapping constants."""

    def test_scope_map_contains_gmail(self):
        """Test SCOPE_MAP contains Gmail scope."""
        assert "gmail" in SCOPE_MAP
        assert "googleapis.com/auth/gmail" in SCOPE_MAP["gmail"]

    def test_scope_map_contains_calendar(self):
        """Test SCOPE_MAP contains Calendar scope."""
        assert "calendar" in SCOPE_MAP
        assert "googleapis.com/auth/calendar" in SCOPE_MAP["calendar"]

    def test_scope_map_contains_contacts(self):
        """Test SCOPE_MAP contains Contacts scope."""
        assert "contacts" in SCOPE_MAP
        assert "googleapis.com/auth/contacts" in SCOPE_MAP["contacts"]

    def test_scope_to_source_type_mapping(self):
        """Test SCOPE_TO_SOURCE_TYPE mappings."""
        assert SCOPE_TO_SOURCE_TYPE["gmail"] == "google_gmail"
        assert SCOPE_TO_SOURCE_TYPE["calendar"] == "google_calendar"
        assert SCOPE_TO_SOURCE_TYPE["contacts"] == "google_contacts"
