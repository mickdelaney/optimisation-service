"""
Authentication and tenant identification
"""
from fastapi import Header, HTTPException, Depends, status
from sqlalchemy.orm import Session
from typing import Optional
import logging

from core.database import get_db
from models import database_models

logger = logging.getLogger(__name__)


class TenantNotFoundError(Exception):
    """Raised when tenant is not found"""
    pass


class TenantInactiveError(Exception):
    """Raised when tenant is inactive"""
    pass


async def get_current_tenant(
    x_api_key: str = Header(..., description="API key for tenant authentication"),
    db: Session = Depends(get_db)
) -> database_models.Tenant:
    """
    Get the current tenant based on API key header

    Args:
        x_api_key: API key from X-API-Key header
        db: Database session

    Returns:
        Tenant object

    Raises:
        HTTPException: If tenant not found or inactive
    """
    tenant = db.query(database_models.Tenant).filter(
        database_models.Tenant.api_key == x_api_key
    ).first()

    if not tenant:
        logger.warning(f"Invalid API key attempted: {x_api_key[:10]}...")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key"
        )

    if not tenant.is_active:
        logger.warning(f"Inactive tenant attempted access: {tenant.name}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant account is inactive"
        )

    logger.info(f"Authenticated tenant: {tenant.name} (ID: {tenant.id})")
    return tenant


async def get_optional_tenant(
    x_api_key: Optional[str] = Header(None, description="Optional API key for tenant authentication"),
    db: Session = Depends(get_db)
) -> Optional[database_models.Tenant]:
    """
    Get the current tenant based on API key header (optional)
    Used for endpoints that support both authenticated and unauthenticated access

    Args:
        x_api_key: Optional API key from X-API-Key header
        db: Database session

    Returns:
        Tenant object or None
    """
    if not x_api_key:
        return None

    try:
        return await get_current_tenant(x_api_key, db)
    except HTTPException:
        return None
