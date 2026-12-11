import os
from pathlib import Path
from dotenv import load_dotenv

# 加载项目根目录 .env（本地开发时读取，Docker 环境由 compose 注入）
_env_file = Path(__file__).resolve().parent.parent.parent / ".env"
if _env_file.exists():
    load_dotenv(_env_file, override=False)

from fastapi import FastAPI, Depends
from sqlalchemy import String
from sqlalchemy.orm import Session
from . import models, schemas, matching
from .database import engine, get_db, Base
from fastapi.middleware.cors import CORSMiddleware
from typing import List
from app.routers import maintenance_rate, service_level
from app.routers import gpu_price
from app.routers import spare_part
from app.routers import manual_matching_override
from app.routers import quote_history
from app.routers import product_parameter
from app.routers import service_terms
from app.routers import service_personnel
from app.routers import pricing_parameter
from app.routers import single_service
from app.routers import job_position
from app.routers import korea_job_salary
from app.routers import international_quote
from app.routers import dispatch_service
from app.routers import superimposed_price
from app.routers import city_social_insurance
from app.routers import china_city_tier
from app.routers import relocation_vehicle
from app.routers import device_inventory, office_device_inventory
from app.routers import manufacturer as manufacturer_router
from app.routers import device_field_config as device_field_config_router
from app.routers import user_profile, auth
from app.routers import ai_quote
from app.routers import document_parser
from app.routers import lenovo_framework
from app.routers import xfusion_asp
from app.routers import semantic_term
from app.routers import device_spec
from app.routers import server_pricing
from app.routers import storage_pricing
from app.routers import other_pricing
from app.routers import facility_pricing
from app.routers import security_pricing
from app.routers import network_pricing
from app.routers import software_pricing
from app.seed_default_user import ensure_default_user

app = FastAPI(title="智能报价系统API")


@app.get("/health")
def health():
    """供 Docker / 负载均衡 / CI 健康检查"""
    return {"status": "ok"}


def _wait_for_db(max_attempts: int = 30, interval: float = 1.0):
    """等待数据库可用后再执行 create_all / 默认用户，避免容器启动时 postgres 未就绪"""
    from sqlalchemy import text
    for attempt in range(1, max_attempts + 1):
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return
        except Exception as e:
            if attempt == max_attempts:
                raise
            import time
            time.sleep(interval)


@app.on_event("startup")
def on_startup():
    """确保数据库就绪、表存在、默认账户存在"""
    import logging
    logger = logging.getLogger("app.startup")

    _wait_for_db()
    # 优先尝试 Alembic 迁移；若 Alembic 未初始化则退回 create_all
    try:
        from alembic.config import Config
        from alembic import command
        import os
        alembic_ini = os.path.join(os.path.dirname(os.path.dirname(__file__)), "alembic.ini")
        if os.path.exists(alembic_ini):
            alembic_cfg = Config(alembic_ini)
            command.upgrade(alembic_cfg, "head")
            logger.info("Alembic 迁移执行成功")
        else:
            logger.warning("alembic.ini 不存在，退回 create_all")
            Base.metadata.create_all(bind=engine)
    except Exception as e:
        # Alembic 迁移失败时退回 create_all，确保首次部署仍能启动
        logger.error(f"Alembic 迁移失败，退回 create_all: {e}")
        Base.metadata.create_all(bind=engine)
    ensure_default_user()
    from app.database import SessionLocal
    from app.seed_international_quote import ensure_international_quote_data
    db = SessionLocal()
    try:
        ensure_international_quote_data(db)
        from app.seed_xfusion_asp import ensure_xfusion_asp_catalog
        ensure_xfusion_asp_catalog(db)
    finally:
        db.close()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# 轻量中间件：已登录用户每次请求更新 last_active_at（用于在线用户统计）
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from datetime import datetime


class UpdateLastActiveMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        auth_header = request.headers.get("authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]
            from app.auth import decode_token
            user_id = decode_token(token)
            if user_id:
                db = None
                try:
                    from app.database import SessionLocal
                    from app.models.user_profile import UserProfile
                    db = SessionLocal()
                    db.query(UserProfile).filter(UserProfile.id == user_id).update(
                        {"last_active_at": datetime.utcnow()}, synchronize_session=False
                    )
                    db.commit()
                except Exception:
                    if db:
                        db.rollback()
                finally:
                    if db:
                        db.close()
        return response


app.add_middleware(UpdateLastActiveMiddleware)

from fastapi import Query


def _device_field_expression(field: str):
    """Return a safe SQL expression for a filterable device field."""
    from sqlalchemy import func

    device = models.DeviceInventory
    standard_fields = {
        "model_number": device.model_number,
        "manufacturer": func.coalesce(device.manufacturer_name, device.manufacturer),
        "device_series": device.device_series,
        "business_scenario": device.business_scenario,
        "primary_category": device.primary_category,
        "secondary_category": device.secondary_category,
        "tertiary_category": device.tertiary_category,
        "device_grade": device.device_grade,
        "device_price": device.device_price,
        "rack_height_u": device.rack_height_u,
        "remarks": device.remarks,
    }
    if field in standard_fields:
        return standard_fields[field]
    # Unknown keys are treated as configured JSONB extension fields. The key is
    # supplied as a bound value by SQLAlchemy rather than interpolated into SQL.
    return func.coalesce(
        device.type_attributes[field].astext,
        device.custom_attributes[field].astext,
    )


def _build_device_search_query(db: Session, source: str, keyword: str | None, field_filters: str | None):
    from sqlalchemy import or_
    import json
    import re

    q = db.query(models.DeviceInventory)
    if source == 'datacenter':
        q = q.filter(or_(
            models.DeviceInventory.business_scenario.is_(None),
            models.DeviceInventory.business_scenario == '',
            ~models.DeviceInventory.business_scenario.ilike('%办公%')
        ))
    elif source == 'office':
        q = q.filter(models.DeviceInventory.business_scenario.ilike('%办公%'))

    if keyword:
        search_variants = [keyword]
        base_keyword = re.sub(r'[-_]?[A-Za-z]$', '', keyword)
        if base_keyword and base_keyword != keyword:
            search_variants.append(base_keyword)
        if '-' in keyword:
            base_part = keyword.rsplit('-', 1)[0]
            if base_part and base_part not in search_variants:
                search_variants.append(base_part)
        q = q.filter(or_(*[
            models.DeviceInventory.model_number.ilike(f"%{variant}%")
            for variant in search_variants
        ]))

    if field_filters:
        try:
            parsed_filters = json.loads(field_filters)
        except (TypeError, json.JSONDecodeError):
            parsed_filters = {}
        if isinstance(parsed_filters, dict):
            for field, values in parsed_filters.items():
                if isinstance(values, list) and values:
                    expression = _device_field_expression(field)
                    q = q.filter(expression.cast(String).in_([str(value) for value in values]))
    return q

@app.get("/search/")
def search_devices(
    model_number: str = Query(None),
    db: Session = Depends(get_db)
):
    query = db.query(models.DeviceInventory)
    if model_number:
        query = query.filter(models.DeviceInventory.model_number.ilike(f"%{model_number}%"))
    devices = query.all()
    return [
        {col.name: getattr(device, col.name) for col in device.__table__.columns}
        for device in devices
    ]

@app.get("/devices/search/")
def devices_search(
    model: str = Query(None),
    model_number: str = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    source: str = Query('datacenter'),  # datacenter | office | hybrid
    field_filters: str = Query(None),
    sort_by: str = Query('relevance'),
    db: Session = Depends(get_db)
):
    from sqlalchemy import case

    keyword = model or model_number
    q = _build_device_search_query(db, source, keyword, field_filters)
    if sort_by == 'price_asc':
        q = q.order_by(models.DeviceInventory.device_price.asc().nullslast(), models.DeviceInventory.id)
    elif sort_by == 'price_desc':
        q = q.order_by(models.DeviceInventory.device_price.desc().nullslast(), models.DeviceInventory.id)
    elif sort_by == 'model':
        q = q.order_by(models.DeviceInventory.model_number.asc().nullslast(), models.DeviceInventory.id)
    elif keyword:
        q = q.order_by(
            case(
                (models.DeviceInventory.model_number == keyword, 1),
                (models.DeviceInventory.model_number.ilike(f"{keyword}%"), 2),
                else_=3
            ),
            models.DeviceInventory.model_number,
            models.DeviceInventory.id
        )
    else:
        # Stable ordering is required for reliable offset pagination.
        q = q.order_by(models.DeviceInventory.id)

    total = q.count()
    devices = q.offset(offset).limit(limit).all()

    return {
        "data": [
            {col.name: getattr(device, col.name) for col in device.__table__.columns}
            for device in devices
        ],
        "total": total
    }


@app.get("/devices/filter-options/")
def device_filter_options(
    field: str = Query(..., min_length=1, max_length=100),
    model_number: str = Query(None),
    source: str = Query('datacenter'),
    field_filters: str = Query(None),
    db: Session = Depends(get_db),
):
    """Load distinct values for one filter only when its dropdown is opened."""
    import json

    # Exclude the field itself so users can add/remove values from that field
    # while all other active filters continue to constrain its options.
    other_filters = field_filters
    if field_filters:
        try:
            parsed = json.loads(field_filters)
            if isinstance(parsed, dict):
                parsed.pop(field, None)
                other_filters = json.dumps(parsed, ensure_ascii=False)
        except (TypeError, json.JSONDecodeError):
            pass

    expression = _device_field_expression(field)
    q = _build_device_search_query(db, source, model_number, other_filters)
    rows = (
        q.with_entities(expression.label("value"))
        .filter(expression.isnot(None), expression.cast(String) != '')
        .distinct()
        .order_by(expression)
        .all()
    )
    return {"field": field, "values": [str(row.value) for row in rows]}

@app.get("/")
def read_root():
    return {"message": "智能报价系统API"}

@app.post("/match/", response_model=schemas.MatchResponse)
def match_device(request: schemas.MatchRequest, db: Session = Depends(get_db)):
    result = matching.match_device(
        db=db,
        manufacturer=request.manufacturer,
        model=request.model,
        category=request.category,
        source=request.source or 'datacenter'
    )
    return result

@app.post("/bulk-match/", response_model=List[schemas.MatchResponse])
def bulk_match_devices(request: schemas.BulkMatchRequest, db: Session = Depends(get_db)):
    results = []
    for item in request.items:
        result = matching.match_device(
            db=db,
            manufacturer=item.manufacturer,
            model=item.model,
            category=item.category,
            source=item.source or 'datacenter'
        )
        results.append(result)
    return results

app.include_router(maintenance_rate.router)
app.include_router(service_level.router)
app.include_router(product_parameter.router)
app.include_router(gpu_price.router)
app.include_router(spare_part.router)
app.include_router(manual_matching_override.router)
app.include_router(quote_history.router)
app.include_router(service_terms.router)
app.include_router(service_personnel.router)
app.include_router(pricing_parameter.router)
app.include_router(single_service.router)
app.include_router(job_position.router)
app.include_router(korea_job_salary.router)
app.include_router(international_quote.router)
app.include_router(dispatch_service.router)
app.include_router(superimposed_price.router)
app.include_router(city_social_insurance.router)
app.include_router(china_city_tier.router)
app.include_router(relocation_vehicle.router)
app.include_router(device_inventory.router)
app.include_router(office_device_inventory.router)
app.include_router(manufacturer_router.router)
app.include_router(device_field_config_router.router)
app.include_router(user_profile.router)
app.include_router(auth.router)
app.include_router(ai_quote.router)
app.include_router(document_parser.router)
app.include_router(lenovo_framework.router)
app.include_router(xfusion_asp.router)
app.include_router(semantic_term.router)
app.include_router(device_spec.router)
app.include_router(server_pricing.router)
app.include_router(storage_pricing.router)
app.include_router(other_pricing.router)
app.include_router(facility_pricing.router)
app.include_router(security_pricing.router)
app.include_router(network_pricing.router)
app.include_router(software_pricing.router)
