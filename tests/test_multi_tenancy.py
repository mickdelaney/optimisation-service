"""
Tests for multi-tenancy functionality
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from main import app
from core.database import Base, get_db
from models import database_models

# Create in-memory SQLite database for testing
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"
engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Create tables
Base.metadata.create_all(bind=engine)


def override_get_db():
    """Override database dependency for testing"""
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


@pytest.fixture
def setup_tenants():
    """Create test tenants"""
    # Create tenants
    tenant_a = client.post(
        "/api/v1/tenants",
        json={
            "name": "tenant_a",
            "display_name": "Tenant A",
            "api_key": "test_key_a",
            "settings": {}
        }
    )

    tenant_b = client.post(
        "/api/v1/tenants",
        json={
            "name": "tenant_b",
            "display_name": "Tenant B",
            "api_key": "test_key_b",
            "settings": {}
        }
    )

    assert tenant_a.status_code == 201
    assert tenant_b.status_code == 201

    return tenant_a.json(), tenant_b.json()


def test_create_tenant():
    """Test creating a new tenant"""
    response = client.post(
        "/api/v1/tenants",
        json={
            "name": "test_tenant",
            "display_name": "Test Tenant",
            "api_key": "test_api_key_123",
            "settings": {"rate_limit": 1000}
        }
    )

    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "test_tenant"
    assert data["display_name"] == "Test Tenant"
    assert data["is_active"] is True


def test_campaign_requires_auth():
    """Test that campaign creation requires authentication"""
    response = client.post(
        "/api/v1/campaigns",
        json={
            "name": "test_campaign",
            "campaign_type": "multi_armed",
            "algorithm": "thompson_sampling"
        }
    )

    assert response.status_code == 422  # Missing required header


def test_tenant_isolation(setup_tenants):
    """Test that tenants can only access their own data"""
    tenant_a, tenant_b = setup_tenants

    # Tenant A creates a campaign
    response = client.post(
        "/api/v1/campaigns",
        headers={"X-API-Key": "test_key_a"},
        json={
            "name": "campaign_a",
            "campaign_type": "multi_armed",
            "algorithm": "thompson_sampling"
        }
    )
    assert response.status_code == 201
    campaign_a = response.json()

    # Tenant B creates a campaign with the same name
    response = client.post(
        "/api/v1/campaigns",
        headers={"X-API-Key": "test_key_b"},
        json={
            "name": "campaign_a",  # Same name, different tenant
            "campaign_type": "multi_armed",
            "algorithm": "ucb"
        }
    )
    assert response.status_code == 201
    campaign_b = response.json()

    # Verify campaigns are different
    assert campaign_a["id"] != campaign_b["id"]
    assert campaign_a["tenant_id"] != campaign_b["tenant_id"]

    # Tenant A can only see their campaign
    response = client.get(
        "/api/v1/campaigns",
        headers={"X-API-Key": "test_key_a"}
    )
    assert response.status_code == 200
    campaigns = response.json()
    assert len(campaigns) == 1
    assert campaigns[0]["name"] == "campaign_a"
    assert campaigns[0]["algorithm"] == "thompson_sampling"

    # Tenant B can only see their campaign
    response = client.get(
        "/api/v1/campaigns",
        headers={"X-API-Key": "test_key_b"}
    )
    assert response.status_code == 200
    campaigns = response.json()
    assert len(campaigns) == 1
    assert campaigns[0]["name"] == "campaign_a"
    assert campaigns[0]["algorithm"] == "ucb"


def test_cross_tenant_access_prevented(setup_tenants):
    """Test that tenants cannot access other tenants' campaigns"""
    tenant_a, tenant_b = setup_tenants

    # Tenant A creates a campaign
    response = client.post(
        "/api/v1/campaigns",
        headers={"X-API-Key": "test_key_a"},
        json={
            "name": "private_campaign",
            "campaign_type": "multi_armed",
            "algorithm": "thompson_sampling"
        }
    )
    assert response.status_code == 201
    campaign_a = response.json()
    campaign_a_id = campaign_a["id"]

    # Tenant B tries to add an arm to Tenant A's campaign
    response = client.post(
        f"/api/v1/campaigns/{campaign_a_id}/arms",
        headers={"X-API-Key": "test_key_b"},
        json={
            "name": "malicious_arm",
            "content": {"subject": "Hacked"}
        }
    )
    assert response.status_code == 404  # Campaign not found for this tenant


def test_invalid_api_key():
    """Test that invalid API keys are rejected"""
    response = client.post(
        "/api/v1/campaigns",
        headers={"X-API-Key": "invalid_key"},
        json={
            "name": "test_campaign",
            "campaign_type": "multi_armed",
            "algorithm": "thompson_sampling"
        }
    )

    assert response.status_code == 401
    assert "Invalid API key" in response.json()["detail"]


def test_inactive_tenant():
    """Test that inactive tenants cannot access the service"""
    # Create tenant
    response = client.post(
        "/api/v1/tenants",
        json={
            "name": "inactive_tenant",
            "display_name": "Inactive Tenant",
            "api_key": "inactive_key",
            "settings": {}
        }
    )
    assert response.status_code == 201
    tenant = response.json()

    # Deactivate tenant
    response = client.patch(
        f"/api/v1/tenants/{tenant['id']}",
        json={"is_active": False}
    )
    assert response.status_code == 200

    # Try to create campaign with inactive tenant
    response = client.post(
        "/api/v1/campaigns",
        headers={"X-API-Key": "inactive_key"},
        json={
            "name": "test_campaign",
            "campaign_type": "multi_armed",
            "algorithm": "thompson_sampling"
        }
    )

    assert response.status_code == 403
    assert "inactive" in response.json()["detail"].lower()


def test_list_tenants():
    """Test listing tenants"""
    # Create some tenants
    for i in range(3):
        client.post(
            "/api/v1/tenants",
            json={
                "name": f"tenant_{i}",
                "display_name": f"Tenant {i}",
                "api_key": f"key_{i}",
                "settings": {}
            }
        )

    # List all tenants
    response = client.get("/api/v1/tenants")
    assert response.status_code == 200
    tenants = response.json()
    assert len(tenants) >= 3


def test_update_tenant():
    """Test updating tenant details"""
    # Create tenant
    response = client.post(
        "/api/v1/tenants",
        json={
            "name": "update_test",
            "display_name": "Original Name",
            "api_key": "update_key",
            "settings": {"feature_a": True}
        }
    )
    assert response.status_code == 201
    tenant = response.json()

    # Update tenant
    response = client.patch(
        f"/api/v1/tenants/{tenant['id']}",
        json={
            "display_name": "Updated Name",
            "settings": {"feature_a": False, "feature_b": True}
        }
    )
    assert response.status_code == 200
    updated = response.json()
    assert updated["display_name"] == "Updated Name"
    assert updated["settings"]["feature_b"] is True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
