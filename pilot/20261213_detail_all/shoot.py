#!/usr/bin/env python3
"""打开各设备库详情抽屉并整页截图（抽屉按内容高度展开）。

用法：python pilot/20261213_detail_all/shoot.py [前端地址，默认 http://127.0.0.1:3108]
"""
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:3108"
OUT = Path(__file__).resolve().parent

# (文件名, 视图, 搜索词, 行内型号文本)
CASES = [
    ("server_PowerEdge_R760_dell_base", "server-devices", "PowerEdge R760", "PowerEdge R760"),
    ("server_ThinkSystem_SR650_V3", "server-devices", "SR650 V3", "ThinkSystem SR650 V3"),
    ("storage_ME5012", "storage-devices", "ME5012", "ME5012"),
    ("other_KX-232", "other-devices", "KX-232", "KX-232"),
    ("network_7816LR3", "network-devices", "7816LR3", "7816LR3"),
    ("security_NSG9000-TZ50M-Q", "security-devices", "NSG9000-TZ50M-Q", "NSG9000-TZ50M-Q"),
    ("facility_SYMF1600KH", "facility-devices", "SYMF1600KH", "SYMF1600KH"),
    ("software_MongoDB_1.0", "software-devices", "MongoDB 1.0", "MongoDB 1.0"),
    ("software_RouterOS_non_standalone", "software-devices", "RouterOS", "RouterOS"),
]


def shoot(page, name, view, keyword, model):
    page.set_viewport_size({"width": 1600, "height": 1000})
    page.goto(f"{BASE}/?view={view}", wait_until="networkidle")
    box = page.locator(".page-hero .search-bar input, .main-pane input.search-input").first
    box.fill(keyword)
    box.press("Enter")
    page.wait_for_timeout(1500)
    page.locator(".page-hero ~ .workspace table tbody tr, .main-pane table tbody tr").filter(has=page.get_by_text(model, exact=True)).first.click()
    drawer = page.locator("aside.detail-drawer")
    drawer.wait_for()
    page.wait_for_selector("aside.detail-drawer .state-box.compact", state="detached", timeout=20000)
    page.wait_for_timeout(1500)
    height = drawer.evaluate("el => el.scrollHeight")
    page.set_viewport_size({"width": 1600, "height": min(height + 40, 16000)})
    page.wait_for_timeout(500)
    titles = drawer.locator(".drawer-section > h4").all_inner_texts()
    drawer.screenshot(path=str(OUT / f"{name}.png"))
    print(name, " → ".join(titles))


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("CHROME_BIN") or None)
        page = browser.new_page(device_scale_factor=2)
        for case in CASES:
            try:
                shoot(page, *case)
            except Exception as e:  # noqa: BLE001
                print(case[0], "FAILED", e)
                page.screenshot(path=str(OUT / f"{case[0]}_FAILED.png"))
        browser.close()


if __name__ == "__main__":
    main()
