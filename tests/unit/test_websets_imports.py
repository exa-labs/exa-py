from unittest.mock import MagicMock, patch

import pytest

from exa_py.websets.imports.client import ImportsClient
from exa_py.websets.types import (
    CreateImportParameters,
    UpdateImport,
    ImportFormat,
    WebsetCompanyEntity,
)

# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def parent_mock():
    """Mock parent client."""
    mock = MagicMock()
    return mock

@pytest.fixture
def imports_client(parent_mock):
    """Create ImportsClient with mocked parent."""
    return ImportsClient(parent_mock)

@pytest.fixture
def sample_create_import_response():
    """Sample response for create import."""
    return {
        "id": "import_123",
        "object": "import",
        "title": "Sample Company Data",
        "format": "csv",
        "entity": {"type": "company"},
        "size": 1024.0,
        "count": 100.0,
        "status": "pending",
        "csv": {"identifier": 1},
        "metadata": {"source": "test"},
        "createdAt": "2023-01-01T00:00:00Z",
        "updatedAt": "2023-01-01T00:00:00Z",
        "uploadUrl": "https://example.com/upload",
        "uploadValidUntil": "2023-01-01T01:00:00Z",
        "failedAt": None,
        "failedReason": None,
        "failedMessage": None
    }

@pytest.fixture
def sample_import_response():
    """Sample response for import."""
    return {
        "id": "import_123",
        "object": "import",
        "title": "Sample Company Data",
        "format": "csv",
        "entity": {"type": "company"},
        "size": 1024.0,
        "count": 100.0,
        "status": "completed",
        "csv": {"identifier": 1},
        "metadata": {"source": "test"},
        "createdAt": "2023-01-01T00:00:00Z",
        "updatedAt": "2023-01-01T00:05:00Z",
        "completedAt": "2023-01-01T00:05:00Z",
        "failedAt": None,
        "failedReason": None,
        "failedMessage": None
    }

# ============================================================================
# ImportsClient Tests
# ============================================================================

def test_create_import_basic(imports_client, parent_mock, sample_create_import_response):
    """A typed create sends the parameters as the camelCase body."""
    parent_mock.request.return_value = sample_create_import_response

    params = CreateImportParameters(
        title="Sample Company Data",
        format=ImportFormat.csv,
        entity=WebsetCompanyEntity(type="company"),
        size=1024.0,
        count=100
    )

    result = imports_client.create(params)

    parent_mock.request.assert_called_once_with(
        "/websets/v0/imports",
        data={
            "size": 1024.0,
            "count": 100.0,
            "title": "Sample Company Data",
            "format": "csv",
            "entity": {"type": "company"},
        },
        method="POST",
        params=None,
    )
    assert result.id == "import_123"
    assert result.status == "pending"
    assert result.upload_url == "https://example.com/upload"

def test_create_import_with_dict_params(imports_client, parent_mock, sample_create_import_response):
    """A dict create sends the dict as the body."""
    parent_mock.request.return_value = sample_create_import_response

    params = {
        "title": "Dict Import",
        "format": "csv",
        "entity": {"type": "company"},
        "size": 512.0,
        "count": 50
    }

    imports_client.create(params)

    parent_mock.request.assert_called_once_with(
        "/websets/v0/imports", data=params, method="POST", params=None
    )

def test_get_import(imports_client, parent_mock, sample_import_response):
    parent_mock.request.return_value = sample_import_response

    result = imports_client.get("import_123")

    parent_mock.request.assert_called_once_with(
        "/websets/v0/imports/import_123", data=None, method="GET", params=None
    )
    assert result.id == "import_123"
    assert result.status == "completed"

def test_list_imports(imports_client, parent_mock, sample_import_response):
    parent_mock.request.return_value = {
        "data": [sample_import_response],
        "hasMore": True,
        "nextCursor": "cursor_123"
    }

    result = imports_client.list(cursor="prev_cursor", limit=25)

    parent_mock.request.assert_called_once_with(
        "/websets/v0/imports",
        data=None,
        method="GET",
        params={"cursor": "prev_cursor", "limit": 25},
    )
    assert len(result.data) == 1
    assert result.has_more is True
    assert result.next_cursor == "cursor_123"

@pytest.mark.parametrize(
    "params", [UpdateImport(title="Updated Title"), {"title": "Updated Title"}], ids=["model", "dict"]
)
def test_update_import(imports_client, parent_mock, sample_import_response, params):
    parent_mock.request.return_value = {**sample_import_response, "title": "Updated Title"}

    result = imports_client.update("import_123", params)

    parent_mock.request.assert_called_once_with(
        "/websets/v0/imports/import_123",
        data={"title": "Updated Title"},
        method="PATCH",
        params=None,
    )
    assert result.title == "Updated Title"

def test_delete_import(imports_client, parent_mock, sample_import_response):
    parent_mock.request.return_value = sample_import_response

    result = imports_client.delete("import_123")

    parent_mock.request.assert_called_once_with(
        "/websets/v0/imports/import_123", data=None, method="DELETE", params=None
    )
    assert result.id == "import_123"

# ============================================================================
# wait_until_completed Tests
# ============================================================================

@patch('time.sleep')
@patch('time.time')
def test_wait_until_completed_success(mock_time, mock_sleep, imports_client, parent_mock, sample_import_response):
    """Test waiting until import completes successfully."""
    # Mock time to control timeout
    mock_time.side_effect = [0, 10, 15]  # Start time, first check, second check
    
    # First call returns pending, second returns completed
    pending_response = sample_import_response.copy()
    pending_response["status"] = "pending"
    completed_response = sample_import_response.copy()
    completed_response["status"] = "completed"
    
    parent_mock.request.side_effect = [pending_response, completed_response]

    result = imports_client.wait_until_completed("import_123")

    assert result.status == "completed"
    assert parent_mock.request.call_count == 2
    mock_sleep.assert_called_once_with(5)

@patch('time.sleep')
@patch('time.time')
def test_wait_until_completed_timeout(mock_time, mock_sleep, imports_client, parent_mock, sample_import_response):
    """Test timeout when waiting for import completion."""
    # Mock time to simulate timeout
    mock_time.side_effect = [0, 10, 20, 30, 40]  # Exceed timeout
    
    pending_response = sample_import_response.copy()
    pending_response["status"] = "pending"
    parent_mock.request.return_value = pending_response

    with pytest.raises(TimeoutError, match="did not complete within 30 seconds"):
        imports_client.wait_until_completed("import_123", timeout=30)

    assert parent_mock.request.call_count >= 1

def test_metadata_preservation(imports_client, parent_mock, sample_import_response):
    """Test that metadata keys preserve their original case format."""
    test_metadata = {
        "snake_case_key": "value1",
        "camelCaseKey": "value2",
        "UPPER_CASE": "value3"
    }
    
    updated_response = sample_import_response.copy()
    updated_response["metadata"] = test_metadata
    parent_mock.request.return_value = updated_response
    
    params = UpdateImport(metadata=test_metadata)
    result = imports_client.update("import_123", params)
    
    assert result.metadata == test_metadata
    
    # Verify the request preserves metadata case
    call_data = parent_mock.request.call_args[1]['data']
    assert call_data["metadata"] == test_metadata
