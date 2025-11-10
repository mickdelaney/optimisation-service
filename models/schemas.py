"""
Pydantic schemas for API request/response validation
"""
from pydantic import BaseModel, Field, field_validator
from typing import Dict, Any, Optional, List
from datetime import datetime
from enum import Enum


# Tenant Schemas
class TenantCreate(BaseModel):
    """Schema for creating a new tenant"""
    name: str = Field(..., min_length=1, max_length=255)
    display_name: str = Field(..., min_length=1, max_length=255)
    api_key: str = Field(..., min_length=1, max_length=255)
    settings: Optional[Dict[str, Any]] = Field(default={})

    class Config:
        json_schema_extra = {
            "example": {
                "name": "acme_corp",
                "display_name": "ACME Corporation",
                "api_key": "sk_live_abcdef123456",
                "settings": {
                    "rate_limit": 1000,
                    "webhooks_enabled": True
                }
            }
        }


class TenantResponse(BaseModel):
    """Schema for tenant response"""
    id: int
    name: str
    display_name: str
    is_active: bool
    settings: Dict[str, Any]
    created_at: datetime
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True


class TenantUpdate(BaseModel):
    """Schema for updating a tenant"""
    display_name: Optional[str] = Field(None, min_length=1, max_length=255)
    is_active: Optional[bool] = None
    settings: Optional[Dict[str, Any]] = None


class CampaignType(str, Enum):
    """Campaign types"""
    MULTI_ARMED = "multi_armed"
    CONTEXTUAL = "contextual"


class AlgorithmType(str, Enum):
    """Bandit algorithm types"""
    EPSILON_GREEDY = "epsilon_greedy"
    UCB = "ucb"
    THOMPSON_SAMPLING = "thompson_sampling"
    LINUCB = "linucb"


class EventType(str, Enum):
    """Event types for tracking"""
    IMPRESSION = "impression"
    CLICK = "click"
    CONVERSION = "conversion"


# Campaign Schemas
class CampaignCreate(BaseModel):
    """Schema for creating a new campaign"""
    name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = Field(None, max_length=1000)
    campaign_type: CampaignType
    algorithm: AlgorithmType
    exploration_rate: float = Field(default=0.1, ge=0.0, le=1.0)
    confidence_level: float = Field(default=2.0, ge=0.0)

    class Config:
        json_schema_extra = {
            "example": {
                "name": "email_subject_line_test_q4",
                "description": "Q4 email subject line optimization",
                "campaign_type": "multi_armed",
                "algorithm": "thompson_sampling",
                "exploration_rate": 0.1
            }
        }


class CampaignResponse(BaseModel):
    """Schema for campaign response"""
    id: int
    tenant_id: int
    name: str
    description: Optional[str]
    campaign_type: str
    algorithm: str
    is_active: bool
    exploration_rate: float
    confidence_level: float
    created_at: datetime
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True


# Arm Schemas
class ArmCreate(BaseModel):
    """Schema for creating a new arm"""
    name: str = Field(..., min_length=1, max_length=255)
    content: Dict[str, Any] = Field(...)
    
    @field_validator('content')
    @classmethod
    def validate_content(cls, v):
        if not v:
            raise ValueError("Content cannot be empty")
        return v
    
    class Config:
        json_schema_extra = {
            "example": {
                "name": "subject_variant_a",
                "content": {
                    "subject": "50% Off Everything - Limited Time!",
                    "preview_text": "Don't miss out on our biggest sale"
                }
            }
        }


class ArmResponse(BaseModel):
    """Schema for arm response"""
    id: int
    campaign_id: int
    name: str
    content: Dict[str, Any]
    total_pulls: int
    total_rewards: float
    mean_reward: float
    is_active: bool
    created_at: datetime
    
    class Config:
        from_attributes = True


class ArmStatistics(BaseModel):
    """Detailed statistics for an arm"""
    id: int
    name: str
    content: Dict[str, Any]
    total_pulls: int
    total_rewards: float
    mean_reward: float
    confidence_interval: Optional[tuple[float, float]] = None
    conversion_rate: Optional[float] = None
    
    class Config:
        from_attributes = True


# Selection Schemas
class SelectionRequest(BaseModel):
    """Request for arm selection"""
    campaign_name: str = Field(..., min_length=1)
    context: Optional[Dict[str, Any]] = Field(default=None)
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "campaign_name": "email_subject_line_test_q4",
                "context": {
                    "user_segment": "high_value",
                    "time_of_day": "morning",
                    "day_of_week": "monday"
                },
                "user_id": "user_12345"
            }
        }


class SelectionResponse(BaseModel):
    """Response from arm selection"""
    campaign_id: int
    arm_id: int
    arm_name: str
    content: Dict[str, Any]
    algorithm: str
    exploration: bool = Field(..., description="Whether this was an exploration choice")
    confidence: Optional[float] = Field(None, description="Confidence score if applicable")
    
    class Config:
        json_schema_extra = {
            "example": {
                "campaign_id": 1,
                "arm_id": 3,
                "arm_name": "subject_variant_a",
                "content": {
                    "subject": "50% Off Everything - Limited Time!",
                    "preview_text": "Don't miss out on our biggest sale"
                },
                "algorithm": "thompson_sampling",
                "exploration": False,
                "confidence": 0.87
            }
        }


# Reward Schemas
class RewardRequest(BaseModel):
    """Request for recording a reward"""
    campaign_name: str = Field(..., min_length=1)
    arm_id: int = Field(..., gt=0)
    reward: float = Field(..., ge=0.0)
    event_type: EventType = EventType.IMPRESSION
    context: Optional[Dict[str, Any]] = None
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "campaign_name": "email_subject_line_test_q4",
                "arm_id": 3,
                "reward": 1.0,
                "event_type": "click",
                "user_id": "user_12345",
                "metadata": {
                    "email_client": "gmail",
                    "device": "mobile"
                }
            }
        }


class RewardResponse(BaseModel):
    """Response after recording a reward"""
    event_id: int
    campaign_id: int
    arm_id: int
    reward: float
    updated_statistics: Dict[str, float]
    
    class Config:
        json_schema_extra = {
            "example": {
                "event_id": 12345,
                "campaign_id": 1,
                "arm_id": 3,
                "reward": 1.0,
                "updated_statistics": {
                    "total_pulls": 150,
                    "total_rewards": 45.0,
                    "mean_reward": 0.3
                }
            }
        }


# Analytics Schemas
class CampaignAnalytics(BaseModel):
    """Analytics for a campaign"""
    campaign_id: int
    campaign_name: str
    algorithm: str
    total_pulls: int
    total_rewards: float
    overall_mean_reward: float
    arm_statistics: List[ArmStatistics]
    best_arm: Optional[ArmStatistics] = None
    exploration_rate: float
    regret_estimate: Optional[float] = None
    
    class Config:
        from_attributes = True
