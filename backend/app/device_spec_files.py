"""设备规格库 · PDF 附件正式目录解析。

正式根目录（可用环境变量 DEVICE_SPEC_PDF_ROOT 覆盖）：
  <项目根>/data/device_specs/pdfs/

库内 pdf_filename 存相对该根目录的路径，例如：
  存储-戴尔易安信/h14957-unity-all-flash-family-ss.pdf
  主机-国际商业机器/g320987845-pSeries-Facts-200110.pdf

采集阶段的 pilot/规格收集清单/... 仅为临时源，运行时不从此处读文件。
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
_DEFAULT_PDF_ROOT = _PROJECT_ROOT / "data" / "device_specs" / "pdfs"


def pdf_root() -> Path:
    override = (os.getenv("DEVICE_SPEC_PDF_ROOT") or "").strip()
    if override:
        return Path(override).expanduser().resolve()
    return _DEFAULT_PDF_ROOT.resolve()


def resolve_pdf(relative_name: Optional[str]) -> Optional[Path]:
    """将库内相对路径解析为安全的本地 PDF 绝对路径；不存在或非法则返回 None。"""
    if not relative_name:
        return None
    rel = str(relative_name).strip().replace("\\", "/")
    if not rel or rel.startswith("/") or ".." in Path(rel).parts:
        return None
    if not rel.lower().endswith(".pdf"):
        return None
    root = pdf_root()
    candidate = (root / rel).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        return None
    if candidate.is_file():
        return candidate
    return None


def has_pdf(relative_name: Optional[str]) -> bool:
    return resolve_pdf(relative_name) is not None
