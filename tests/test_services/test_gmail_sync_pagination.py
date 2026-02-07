"""Tests for Gmail sync pagination fixes.

Verifies that:
1. Full sync paginates through ALL message IDs (no maxResults cap).
2. Incremental sync paginates through ALL history pages.
3. The [:100] processing cap is removed — all message IDs are fetched.
4. Individual message fetches are still batched (one .get() per ID).
"""

from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from backend.services.sync.gmail_sync import sync_gmail


def _make_msg(msg_id: str) -> dict:
    """Return a minimal Gmail message response."""
    return {
        "id": msg_id,
        "threadId": f"t-{msg_id}",
        "snippet": f"snippet-{msg_id}",
        "labelIds": ["INBOX"],
        "payload": {
            "headers": [
                {"name": "Subject", "value": f"Subj {msg_id}"},
                {"name": "From", "value": "a@b.com"},
            ]
        },
    }


class TestFullSyncPagination:
    """Full sync (cursor=None) must page through all messages."""

    @pytest.fixture
    def user_id(self):
        return uuid4()

    @pytest.fixture
    def mock_storage(self):
        storage = MagicMock()
        storage.write_memory = AsyncMock(return_value="path.json")
        return storage

    @pytest.mark.asyncio
    async def test_full_sync_fetches_all_pages(self, user_id, mock_storage):
        """Two pages of message IDs should all be synced."""
        with patch("backend.services.sync.gmail_sync.build") as mock_build:
            svc = MagicMock()
            mock_build.return_value = svc

            svc.users().getProfile().execute.return_value = {"historyId": "500"}

            # Page 1 → 3 messages + nextPageToken
            # Page 2 → 2 messages, no nextPageToken
            call_count = {"n": 0}

            def list_side_effect(**kwargs):
                mock_resp = MagicMock()
                call_count["n"] += 1
                if call_count["n"] == 1:
                    mock_resp.execute.return_value = {
                        "messages": [{"id": f"m{i}"} for i in range(3)],
                        "nextPageToken": "page2",
                    }
                else:
                    mock_resp.execute.return_value = {
                        "messages": [{"id": f"m{i}"} for i in range(3, 5)],
                    }
                return mock_resp

            svc.users().messages().list = list_side_effect

            def get_side_effect(**kwargs):
                mock_resp = MagicMock()
                mock_resp.execute.return_value = _make_msg(kwargs["id"])
                return mock_resp

            svc.users().messages().get = get_side_effect

            items, cursor, raw_items = await sync_gmail(
                user_id, MagicMock(), mock_storage, None
            )

        assert items == 5
        assert len(raw_items) == 5
        assert cursor == "500"
        assert mock_storage.write_memory.call_count == 5

    @pytest.mark.asyncio
    async def test_full_sync_no_max_results_param(self, user_id, mock_storage):
        """list() must NOT include maxResults so Gmail returns all IDs."""
        with patch("backend.services.sync.gmail_sync.build") as mock_build:
            svc = MagicMock()
            mock_build.return_value = svc

            svc.users().getProfile().execute.return_value = {"historyId": "1"}

            captured_kwargs = {}

            def list_side_effect(**kwargs):
                captured_kwargs.update(kwargs)
                mock_resp = MagicMock()
                mock_resp.execute.return_value = {"messages": []}
                return mock_resp

            svc.users().messages().list = list_side_effect

            await sync_gmail(user_id, MagicMock(), mock_storage, None)

        assert "maxResults" not in captured_kwargs

    @pytest.mark.asyncio
    async def test_full_sync_single_page(self, user_id, mock_storage):
        """Single page (no nextPageToken) should work fine."""
        with patch("backend.services.sync.gmail_sync.build") as mock_build:
            svc = MagicMock()
            mock_build.return_value = svc

            svc.users().getProfile().execute.return_value = {"historyId": "10"}

            def list_side_effect(**kwargs):
                mock_resp = MagicMock()
                mock_resp.execute.return_value = {
                    "messages": [{"id": "only1"}],
                }
                return mock_resp

            svc.users().messages().list = list_side_effect

            def get_side_effect(**kwargs):
                mock_resp = MagicMock()
                mock_resp.execute.return_value = _make_msg("only1")
                return mock_resp

            svc.users().messages().get = get_side_effect

            items, cursor, raw_items = await sync_gmail(
                user_id, MagicMock(), mock_storage, None
            )

        assert items == 1
        assert len(raw_items) == 1


class TestIncrementalSyncPagination:
    """Incremental sync (cursor != None) must page through history API."""

    @pytest.fixture
    def user_id(self):
        return uuid4()

    @pytest.fixture
    def mock_storage(self):
        storage = MagicMock()
        storage.write_memory = AsyncMock(return_value="path.json")
        return storage

    @pytest.mark.asyncio
    async def test_incremental_paginates_history(self, user_id, mock_storage):
        """Two history pages should yield all message IDs."""
        with patch("backend.services.sync.gmail_sync.build") as mock_build:
            svc = MagicMock()
            mock_build.return_value = svc

            svc.users().getProfile().execute.return_value = {"historyId": "999"}

            call_count = {"n": 0}

            def history_list_side_effect(**kwargs):
                mock_resp = MagicMock()
                call_count["n"] += 1
                if call_count["n"] == 1:
                    mock_resp.execute.return_value = {
                        "history": [
                            {"messagesAdded": [{"message": {"id": f"h{i}"}} for i in range(3)]}
                        ],
                        "nextPageToken": "hpage2",
                    }
                else:
                    mock_resp.execute.return_value = {
                        "history": [
                            {"messagesAdded": [{"message": {"id": f"h{i}"}} for i in range(3, 5)]}
                        ],
                    }
                return mock_resp

            svc.users().history().list = history_list_side_effect

            def get_side_effect(**kwargs):
                mock_resp = MagicMock()
                mock_resp.execute.return_value = _make_msg(kwargs["id"])
                return mock_resp

            svc.users().messages().get = get_side_effect

            items, cursor, raw_items = await sync_gmail(
                user_id, MagicMock(), mock_storage, "old_cursor"
            )

        assert items == 5
        assert len(raw_items) == 5
        assert cursor == "999"

    @pytest.mark.asyncio
    async def test_incremental_no_100_cap(self, user_id, mock_storage):
        """More than 100 messages should all be processed (no [:100] slice)."""
        with patch("backend.services.sync.gmail_sync.build") as mock_build:
            svc = MagicMock()
            mock_build.return_value = svc

            svc.users().getProfile().execute.return_value = {"historyId": "9999"}

            # Single history page with 150 messages
            def history_list_side_effect(**kwargs):
                mock_resp = MagicMock()
                mock_resp.execute.return_value = {
                    "history": [
                        {
                            "messagesAdded": [
                                {"message": {"id": f"m{i}"}} for i in range(150)
                            ]
                        }
                    ],
                }
                return mock_resp

            svc.users().history().list = history_list_side_effect

            def get_side_effect(**kwargs):
                mock_resp = MagicMock()
                mock_resp.execute.return_value = _make_msg(kwargs["id"])
                return mock_resp

            svc.users().messages().get = get_side_effect

            items, cursor, raw_items = await sync_gmail(
                user_id, MagicMock(), mock_storage, "old"
            )

        assert items == 150
        assert len(raw_items) == 150
        assert mock_storage.write_memory.call_count == 150

    @pytest.mark.asyncio
    async def test_incremental_passes_page_token(self, user_id, mock_storage):
        """The second history().list() call should include pageToken."""
        with patch("backend.services.sync.gmail_sync.build") as mock_build:
            svc = MagicMock()
            mock_build.return_value = svc

            svc.users().getProfile().execute.return_value = {"historyId": "1"}

            captured_calls = []

            def history_list_side_effect(**kwargs):
                captured_calls.append(dict(kwargs))
                mock_resp = MagicMock()
                if len(captured_calls) == 1:
                    mock_resp.execute.return_value = {
                        "history": [],
                        "nextPageToken": "tok2",
                    }
                else:
                    mock_resp.execute.return_value = {"history": []}
                return mock_resp

            svc.users().history().list = history_list_side_effect

            await sync_gmail(user_id, MagicMock(), mock_storage, "cur")

        assert len(captured_calls) == 2
        assert "pageToken" not in captured_calls[0]
        assert captured_calls[1]["pageToken"] == "tok2"


class TestFullSyncPaginationMultiPage:
    """Edge cases for full sync multi-page behaviour."""

    @pytest.fixture
    def user_id(self):
        return uuid4()

    @pytest.fixture
    def mock_storage(self):
        storage = MagicMock()
        storage.write_memory = AsyncMock(return_value="path.json")
        return storage

    @pytest.mark.asyncio
    async def test_full_sync_passes_page_token(self, user_id, mock_storage):
        """Second messages().list() call should contain pageToken."""
        with patch("backend.services.sync.gmail_sync.build") as mock_build:
            svc = MagicMock()
            mock_build.return_value = svc

            svc.users().getProfile().execute.return_value = {"historyId": "1"}

            captured_calls = []

            def list_side_effect(**kwargs):
                captured_calls.append(dict(kwargs))
                mock_resp = MagicMock()
                if len(captured_calls) == 1:
                    mock_resp.execute.return_value = {
                        "messages": [],
                        "nextPageToken": "pg2",
                    }
                else:
                    mock_resp.execute.return_value = {"messages": []}
                return mock_resp

            svc.users().messages().list = list_side_effect

            await sync_gmail(user_id, MagicMock(), mock_storage, None)

        assert len(captured_calls) == 2
        assert "pageToken" not in captured_calls[0]
        assert captured_calls[1]["pageToken"] == "pg2"

    @pytest.mark.asyncio
    async def test_full_sync_empty_page(self, user_id, mock_storage):
        """Empty first page with no nextPageToken should return 0 items."""
        with patch("backend.services.sync.gmail_sync.build") as mock_build:
            svc = MagicMock()
            mock_build.return_value = svc

            svc.users().getProfile().execute.return_value = {"historyId": "1"}

            def list_side_effect(**kwargs):
                mock_resp = MagicMock()
                mock_resp.execute.return_value = {"messages": []}
                return mock_resp

            svc.users().messages().list = list_side_effect

            items, cursor, raw_items = await sync_gmail(
                user_id, MagicMock(), mock_storage, None
            )

        assert items == 0
        assert raw_items == []
