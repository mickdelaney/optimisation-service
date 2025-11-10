"""
API routes for bandit operations
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from models import schemas, database_models
from core.database import get_db
from core.auth import get_current_tenant
from services.bandit_service import BanditService
from core.monitoring import metrics
from api.health import health_router
import logging

logger = logging.getLogger(__name__)

bandit_router = APIRouter()


@bandit_router.post(
    "/campaigns",
    response_model=schemas.CampaignResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new bandit campaign"
)
async def create_campaign(
    campaign: schemas.CampaignCreate,
    db: Session = Depends(get_db),
    tenant: database_models.Tenant = Depends(get_current_tenant)
):
    """
    Create a new bandit campaign for A/B/n testing

    - **name**: Unique campaign identifier (unique per tenant)
    - **campaign_type**: Either 'multi_armed' or 'contextual'
    - **algorithm**: One of 'epsilon_greedy', 'ucb', 'thompson_sampling', 'linucb'

    Requires X-API-Key header for tenant authentication.
    """
    try:
        service = BanditService(db, tenant)
        db_campaign = service.create_campaign(campaign)
        metrics.increment_counter("campaigns_created")
        metrics.increment_counter(f"tenant_{tenant.id}.campaigns_created")
        return db_campaign
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Error creating campaign: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@bandit_router.post(
    "/campaigns/{campaign_id}/arms",
    response_model=schemas.ArmResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add an arm to a campaign"
)
async def create_arm(
    campaign_id: int,
    arm: schemas.ArmCreate,
    db: Session = Depends(get_db),
    tenant: database_models.Tenant = Depends(get_current_tenant)
):
    """
    Add a new variant (arm) to an existing campaign

    - **name**: Descriptive name for this variant
    - **content**: JSON object containing the variant content (e.g., subject line, body text)

    Requires X-API-Key header for tenant authentication.
    """
    try:
        service = BanditService(db, tenant)
        db_arm = service.create_arm(campaign_id, arm)
        metrics.increment_counter("arms_created")
        metrics.increment_counter(f"tenant_{tenant.id}.arms_created")
        return db_arm
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error creating arm: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@bandit_router.post(
    "/select",
    response_model=schemas.SelectionResponse,
    summary="Select an arm for a user"
)
async def select_arm(
    request: schemas.SelectionRequest,
    db: Session = Depends(get_db),
    tenant: database_models.Tenant = Depends(get_current_tenant)
):
    """
    Select the optimal arm (variant) for a user based on the campaign's algorithm

    This endpoint returns which variant should be shown to the user.
    For contextual bandits, include user/context features in the request.

    Requires X-API-Key header for tenant authentication.
    """
    try:
        service = BanditService(db, tenant)
        campaign, arm, is_exploration, confidence = service.select_arm(request)

        metrics.increment_counter(f"selections.{campaign.algorithm}")
        metrics.increment_counter(f"tenant_{tenant.id}.selections")
        if is_exploration:
            metrics.increment_counter("selections.exploration")
        else:
            metrics.increment_counter("selections.exploitation")

        return schemas.SelectionResponse(
            campaign_id=campaign.id,
            arm_id=arm.id,
            arm_name=arm.name,
            content=arm.content,
            algorithm=campaign.algorithm,
            exploration=is_exploration,
            confidence=confidence
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error selecting arm: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@bandit_router.post(
    "/reward",
    response_model=schemas.RewardResponse,
    summary="Record a reward/conversion"
)
async def record_reward(
    request: schemas.RewardRequest,
    db: Session = Depends(get_db),
    tenant: database_models.Tenant = Depends(get_current_tenant)
):
    """
    Record a reward (e.g., click, conversion) for a selected arm

    This updates the bandit's learning and improves future selections.
    Call this endpoint when the user takes an action (clicks, converts, etc.)

    - **reward**: 1.0 for success, 0.0 for failure (or continuous value)
    - **event_type**: 'impression', 'click', or 'conversion'

    Requires X-API-Key header for tenant authentication.
    """
    try:
        service = BanditService(db, tenant)
        event, arm = service.record_reward(request)

        metrics.increment_counter(f"rewards.{request.event_type.value}")
        metrics.increment_counter(f"tenant_{tenant.id}.rewards")
        metrics.record_gauge(f"arm_{arm.id}.mean_reward", arm.mean_reward)

        return schemas.RewardResponse(
            event_id=event.id,
            campaign_id=event.campaign_id,
            arm_id=arm.id,
            reward=request.reward,
            updated_statistics={
                "total_pulls": arm.total_pulls,
                "total_rewards": arm.total_rewards,
                "mean_reward": arm.mean_reward
            }
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error recording reward: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@bandit_router.get(
    "/campaigns/{campaign_name}/analytics",
    response_model=schemas.CampaignAnalytics,
    summary="Get campaign analytics"
)
async def get_campaign_analytics(
    campaign_name: str,
    db: Session = Depends(get_db),
    tenant: database_models.Tenant = Depends(get_current_tenant)
):
    """
    Get comprehensive analytics and performance metrics for a campaign

    Returns statistics for all arms, overall performance, and recommendations.

    Requires X-API-Key header for tenant authentication.
    """
    try:
        service = BanditService(db, tenant)
        analytics = service.get_campaign_analytics(campaign_name)
        return analytics
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Error fetching analytics: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@bandit_router.get(
    "/campaigns",
    response_model=List[schemas.CampaignResponse],
    summary="List all campaigns"
)
async def list_campaigns(
    active_only: bool = False,
    db: Session = Depends(get_db),
    tenant: database_models.Tenant = Depends(get_current_tenant)
):
    """
    List all campaigns for the authenticated tenant

    - **active_only**: If true, only return active campaigns

    Requires X-API-Key header for tenant authentication.
    """
    query = db.query(database_models.Campaign).filter(
        database_models.Campaign.tenant_id == tenant.id
    )

    if active_only:
        query = query.filter(database_models.Campaign.is_active == True)

    campaigns = query.all()
    return campaigns
