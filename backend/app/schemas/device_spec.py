from typing import List, Optional, Dict, Any
from pydantic import BaseModel, ConfigDict


class DeviceSpecFieldOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    section: Optional[str] = None
    field_name: str
    field_value: str
    sort_order: int = 0


class DeviceSpecProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    batch: str
    source: Optional[str] = None
    product_code: Optional[str] = None
    manufacturer: str
    series: Optional[str] = None
    model: str
    device_category: str
    collection_result: str
    site: Optional[str] = None
    page_url: Optional[str] = None
    collect_date: Optional[str] = None
    channel_type: Optional[str] = None
    channel_note: Optional[str] = None
    pdf_filename: Optional[str] = None
    field_count: int = 0
    remark: Optional[str] = None
    has_pdf: bool = False


class DeviceSpecProductDetailOut(DeviceSpecProductOut):
    fields: List[DeviceSpecFieldOut] = []
    sections: List[Dict[str, Any]] = []


class DeviceSpecListOut(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[DeviceSpecProductOut]


class DeviceSpecFacetsOut(BaseModel):
    device_category: List[str] = []
    collection_result: List[str] = []
    manufacturer: List[str] = []
    series: List[str] = []
    batch: List[str] = []
    site: List[str] = []
    channel_type: List[str] = []
    collect_date: List[str] = []


class DeviceSpecStatsOut(BaseModel):
    total: int
    by_result: Dict[str, int]
    by_category: Dict[str, int]
    with_fields: int
    without_fields: int
