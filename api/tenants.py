"""
API routes for tenant management
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
import logging

from models import schemas, database_models
from core.database import get_db

logger = logging.getLogger(__name__)

tenant_router = APIRouter()


@tenant_router.post(
    "/tenants",
    response_model=schemas.TenantResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new tenant"
)
async def create_tenant(
    tenant: schemas.TenantCreate,
    db: Session = Depends(get_db)
):
    """
    Create a new tenant (3rd party client)

    - **name**: Unique tenant identifier (e.g., 'acme_corp')
    - **display_name**: Human-readable name
    - **api_key**: Authentication key for API access
    - **settings**: Optional tenant-specific configuration
    """
    try:
        # Check if tenant name already exists
        existing = db.query(database_models.Tenant).filter(
            database_models.Tenant.name == tenant.name
        ).first()

        if existing:
            raise HTTPException(
                status_code=400,
                detail=f"Tenant with name '{tenant.name}' already exists"
            )

        # Check if API key already exists
        existing_key = db.query(database_models.Tenant).filter(
            database_models.Tenant.api_key == tenant.api_key
        ).first()

        if existing_key:
            raise HTTPException(
                status_code=400,
                detail="API key already exists"
            )

        # Create tenant
        db_tenant = database_models.Tenant(
            name=tenant.name,
            display_name=tenant.display_name,
            api_key=tenant.api_key,
            settings=tenant.settings,
            is_active=True
        )

        db.add(db_tenant)
        db.commit()
        db.refresh(db_tenant)

        logger.info(f"Created tenant: {db_tenant.name} (ID: {db_tenant.id})")
        return db_tenant

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating tenant: {e}", exc_info=True)
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")


@tenant_router.get(
    "/tenants",
    response_model=List[schemas.TenantResponse],
    summary="List all tenants"
)
async def list_tenants(
    active_only: bool = False,
    db: Session = Depends(get_db)
):
    """
    List all tenants

    - **active_only**: If true, only return active tenants
    """
    try:
        query = db.query(database_models.Tenant)

        if active_only:
            query = query.filter(database_models.Tenant.is_active == True)

        tenants = query.all()
        return tenants

    except Exception as e:
        logger.error(f"Error listing tenants: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@tenant_router.get(
    "/tenants/{tenant_id}",
    response_model=schemas.TenantResponse,
    summary="Get tenant by ID"
)
async def get_tenant(
    tenant_id: int,
    db: Session = Depends(get_db)
):
    """
    Get tenant details by ID
    """
    try:
        tenant = db.query(database_models.Tenant).filter(
            database_models.Tenant.id == tenant_id
        ).first()

        if not tenant:
            raise HTTPException(
                status_code=404,
                detail=f"Tenant with ID {tenant_id} not found"
            )

        return tenant

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting tenant: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@tenant_router.patch(
    "/tenants/{tenant_id}",
    response_model=schemas.TenantResponse,
    summary="Update tenant"
)
async def update_tenant(
    tenant_id: int,
    tenant_update: schemas.TenantUpdate,
    db: Session = Depends(get_db)
):
    """
    Update tenant details

    - **display_name**: Update display name
    - **is_active**: Activate or deactivate tenant
    - **settings**: Update tenant-specific settings
    """
    try:
        tenant = db.query(database_models.Tenant).filter(
            database_models.Tenant.id == tenant_id
        ).first()

        if not tenant:
            raise HTTPException(
                status_code=404,
                detail=f"Tenant with ID {tenant_id} not found"
            )

        # Update fields if provided
        if tenant_update.display_name is not None:
            tenant.display_name = tenant_update.display_name

        if tenant_update.is_active is not None:
            tenant.is_active = tenant_update.is_active

        if tenant_update.settings is not None:
            tenant.settings = tenant_update.settings

        db.commit()
        db.refresh(tenant)

        logger.info(f"Updated tenant: {tenant.name} (ID: {tenant.id})")
        return tenant

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating tenant: {e}", exc_info=True)
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")


@tenant_router.delete(
    "/tenants/{tenant_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete tenant"
)
async def delete_tenant(
    tenant_id: int,
    db: Session = Depends(get_db)
):
    """
    Delete a tenant (WARNING: This will cascade delete all campaigns, arms, and events)
    """
    try:
        tenant = db.query(database_models.Tenant).filter(
            database_models.Tenant.id == tenant_id
        ).first()

        if not tenant:
            raise HTTPException(
                status_code=404,
                detail=f"Tenant with ID {tenant_id} not found"
            )

        db.delete(tenant)
        db.commit()

        logger.info(f"Deleted tenant: {tenant.name} (ID: {tenant.id})")
        return None

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting tenant: {e}", exc_info=True)
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")
