"""
Sample tests for the Marketing Bandit Service
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from main import app
from core.database import Base, get_db
from models import schemas

# Create in-memory SQLite database for testing
SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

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


class TestHealthEndpoints:
    """Test health check endpoints"""
    
    def test_health_check(self):
        """Test basic health check"""
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "healthy"
    
    def test_readiness_check(self):
        """Test readiness check"""
        response = client.get("/health/ready")
        assert response.status_code == 200
        assert response.json()["status"] == "ready"
    
    def test_liveness_check(self):
        """Test liveness check"""
        response = client.get("/health/live")
        assert response.status_code == 200
        assert response.json()["status"] == "alive"


class TestCampaignEndpoints:
    """Test campaign management endpoints"""
    
    def test_create_campaign(self):
        """Test campaign creation"""
        campaign_data = {
            "name": "test_campaign_1",
            "description": "Test campaign",
            "campaign_type": "multi_armed",
            "algorithm": "thompson_sampling",
            "exploration_rate": 0.1
        }
        
        response = client.post("/api/v1/campaigns", json=campaign_data)
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == campaign_data["name"]
        assert data["algorithm"] == campaign_data["algorithm"]
        assert "id" in data
    
    def test_create_duplicate_campaign(self):
        """Test creating duplicate campaign fails"""
        campaign_data = {
            "name": "duplicate_test",
            "campaign_type": "multi_armed",
            "algorithm": "epsilon_greedy"
        }
        
        # First creation should succeed
        response1 = client.post("/api/v1/campaigns", json=campaign_data)
        assert response1.status_code == 201
        
        # Second creation should fail
        response2 = client.post("/api/v1/campaigns", json=campaign_data)
        assert response2.status_code == 400
    
    def test_list_campaigns(self):
        """Test listing campaigns"""
        response = client.get("/api/v1/campaigns")
        assert response.status_code == 200
        assert isinstance(response.json(), list)


class TestArmEndpoints:
    """Test arm management endpoints"""
    
    def setup_method(self):
        """Create a campaign for arm tests"""
        campaign_data = {
            "name": "arm_test_campaign",
            "campaign_type": "multi_armed",
            "algorithm": "ucb"
        }
        response = client.post("/api/v1/campaigns", json=campaign_data)
        self.campaign_id = response.json()["id"]
    
    def test_create_arm(self):
        """Test arm creation"""
        arm_data = {
            "name": "variant_a",
            "content": {
                "subject": "Test Subject Line",
                "preview": "Preview text"
            }
        }
        
        response = client.post(
            f"/api/v1/campaigns/{self.campaign_id}/arms",
            json=arm_data
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == arm_data["name"]
        assert data["content"] == arm_data["content"]
        assert data["total_pulls"] == 0
    
    def test_create_arm_invalid_campaign(self):
        """Test creating arm for non-existent campaign"""
        arm_data = {
            "name": "variant_b",
            "content": {"subject": "Test"}
        }
        
        response = client.post("/api/v1/campaigns/99999/arms", json=arm_data)
        assert response.status_code == 404


class TestBanditOperations:
    """Test bandit selection and reward operations"""
    
    def setup_method(self):
        """Set up campaign with multiple arms"""
        # Create campaign
        campaign_data = {
            "name": "bandit_test_campaign",
            "campaign_type": "multi_armed",
            "algorithm": "thompson_sampling"
        }
        response = client.post("/api/v1/campaigns", json=campaign_data)
        self.campaign_id = response.json()["id"]
        self.campaign_name = campaign_data["name"]
        
        # Create arms
        arms = [
            {"name": "variant_1", "content": {"subject": "Subject 1"}},
            {"name": "variant_2", "content": {"subject": "Subject 2"}},
            {"name": "variant_3", "content": {"subject": "Subject 3"}}
        ]
        
        self.arm_ids = []
        for arm in arms:
            response = client.post(
                f"/api/v1/campaigns/{self.campaign_id}/arms",
                json=arm
            )
            self.arm_ids.append(response.json()["id"])
    
    def test_select_arm(self):
        """Test arm selection"""
        selection_data = {
            "campaign_name": self.campaign_name,
            "user_id": "test_user_1"
        }
        
        response = client.post("/api/v1/select", json=selection_data)
        assert response.status_code == 200
        data = response.json()
        
        assert data["campaign_id"] == self.campaign_id
        assert data["arm_id"] in self.arm_ids
        assert "content" in data
        assert "exploration" in data
    
    def test_record_reward(self):
        """Test recording reward"""
        # First select an arm
        selection_data = {
            "campaign_name": self.campaign_name,
            "user_id": "test_user_2"
        }
        selection_response = client.post("/api/v1/select", json=selection_data)
        arm_id = selection_response.json()["arm_id"]
        
        # Record reward
        reward_data = {
            "campaign_name": self.campaign_name,
            "arm_id": arm_id,
            "reward": 1.0,
            "event_type": "click",
            "user_id": "test_user_2"
        }
        
        response = client.post("/api/v1/reward", json=reward_data)
        assert response.status_code == 200
        data = response.json()
        
        assert "event_id" in data
        assert data["arm_id"] == arm_id
        assert data["reward"] == 1.0
        assert data["updated_statistics"]["total_pulls"] == 1
        assert data["updated_statistics"]["total_rewards"] == 1.0
    
    def test_get_analytics(self):
        """Test getting campaign analytics"""
        # Add some data first
        for i in range(10):
            # Select arm
            selection_response = client.post("/api/v1/select", json={
                "campaign_name": self.campaign_name,
                "user_id": f"test_user_{i}"
            })
            arm_id = selection_response.json()["arm_id"]
            
            # Record reward
            client.post("/api/v1/reward", json={
                "campaign_name": self.campaign_name,
                "arm_id": arm_id,
                "reward": 1.0 if i % 2 == 0 else 0.0,
                "event_type": "click",
                "user_id": f"test_user_{i}"
            })
        
        # Get analytics
        response = client.get(
            f"/api/v1/campaigns/{self.campaign_name}/analytics"
        )
        assert response.status_code == 200
        data = response.json()
        
        assert data["campaign_name"] == self.campaign_name
        assert data["total_pulls"] == 10
        assert len(data["arm_statistics"]) == 3
        assert "best_arm" in data


class TestValidation:
    """Test input validation"""
    
    def test_invalid_algorithm(self):
        """Test creating campaign with invalid algorithm"""
        campaign_data = {
            "name": "invalid_algo_test",
            "campaign_type": "multi_armed",
            "algorithm": "invalid_algorithm"
        }
        
        response = client.post("/api/v1/campaigns", json=campaign_data)
        assert response.status_code == 422  # Validation error
    
    def test_invalid_exploration_rate(self):
        """Test creating campaign with invalid exploration rate"""
        campaign_data = {
            "name": "invalid_rate_test",
            "campaign_type": "multi_armed",
            "algorithm": "epsilon_greedy",
            "exploration_rate": 1.5  # Should be 0-1
        }
        
        response = client.post("/api/v1/campaigns", json=campaign_data)
        assert response.status_code == 422
    
    def test_empty_arm_content(self):
        """Test creating arm with empty content"""
        # Create campaign first
        campaign_response = client.post("/api/v1/campaigns", json={
            "name": "empty_content_test",
            "campaign_type": "multi_armed",
            "algorithm": "ucb"
        })
        campaign_id = campaign_response.json()["id"]
        
        arm_data = {
            "name": "empty_arm",
            "content": {}
        }
        
        response = client.post(
            f"/api/v1/campaigns/{campaign_id}/arms",
            json=arm_data
        )
        assert response.status_code == 422


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
