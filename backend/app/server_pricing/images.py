"""设备图片文件目录。

正式根目录（可用环境变量 DEVICE_IMAGE_ROOT 覆盖）：<项目根>/data/device_images/
  original/<批次>/<标准ID>/<文件名>  原图归档，不改动
  detail/<标准ID>/<文件名>          详情用图，长边 1200 px
  thumb/<标准ID>/<文件名>           列表缩略图，长边 320 px

库内 file_name 存「标准ID/文件名」；对外地址为 /server-pricing/images/<尺寸>/<标准ID>/<文件名>。
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

_PROJECT_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_ROOT = _PROJECT_ROOT / "data" / "device_images"
SIZES = {"detail": 1200, "thumb": 320}
URL_PREFIX = "/server-pricing/images"


def image_root() -> Path:
    override = (os.getenv("DEVICE_IMAGE_ROOT") or "").strip()
    return (Path(override).expanduser() if override else _DEFAULT_ROOT).resolve()


def image_url(size: str, file_name: str) -> str:
    return f"{URL_PREFIX}/{size}/{file_name}"


def thumb_of(url: Optional[str]) -> Optional[str]:
    """库内详情图地址换成缩略图地址；外部链接原样返回。"""
    if url and url.startswith(f"{URL_PREFIX}/detail/"):
        return url.replace(f"{URL_PREFIX}/detail/", f"{URL_PREFIX}/thumb/", 1)
    return url


def resolve(size: str, standard_id: str, name: str) -> Optional[Path]:
    """解析为安全的本地文件路径；尺寸、路径非法或文件不存在返回 None。"""
    if size not in SIZES:
        return None
    for part in (standard_id, name):
        if not part or "/" in part or "\\" in part or part.startswith("."):
            return None
    root = (image_root() / size).resolve()
    candidate = (root / standard_id / name).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        return None
    return candidate if candidate.is_file() else None
