"""Gửi phản hồi. Ảnh chỉ được đọc và mã hoá lúc gửi, gửi xong là bỏ."""
import base64
import gc
import io
import json
import urllib.request
from pathlib import Path

from PIL import Image, ImageOps

import he_thong
from cap_nhat import PHIEN_BAN

URL = ("https://script.google.com/macros/s/AKfycbwmMsvektBirvHA92BqSWOo1JIjXlEXauT6l1vTVBHwtIvEnBY_"
       "3yz0BkDjb8g88-uE/exec")
TEN_APP = "Broom"
KIEU = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
TOI_DA = 1024 * 1024


def nen_anh(duong):
    """Ảnh nhỏ giữ nguyên; ảnh lớn thu về tối đa 1920px và lưu JPEG."""
    p = Path(duong)
    kieu = KIEU[p.suffix.lower()]
    if p.stat().st_size > 30 * TOI_DA:
        raise ValueError("Ảnh quá lớn")
    with Image.open(p) as im:
        if p.stat().st_size <= TOI_DA:
            return {"mimeType": kieu, "data": base64.b64encode(p.read_bytes()).decode()}
        with ImageOps.exif_transpose(im) as xoay, io.BytesIO() as bo:
            xoay.thumbnail((1920, 1920))
            xoay.convert("RGB").save(bo, "JPEG", quality=85)
            return {"mimeType": "image/jpeg", "data": base64.b64encode(bo.getvalue()).decode()}


class _DemGui(io.BytesIO):
    """Báo số byte đã gửi để vẽ thanh tiến trình thật."""

    def read(self, n=-1):
        khoi = super().read(n)
        he_thong.cap_nhat(them=len(khoi))
        return khoi


def gui(form, ngon):
    """Trả về None nếu thành công, ngược lại là khoá thông báo lỗi."""
    sao = form.get("rating")
    if sao not in (1, 2, 3, 4, 5):
        return "ph_thieu_sao"
    d = than = None
    try:
        chu = lambda k: str(form.get(k) or "").strip()[:4000]
        loi, moi = bool(form.get("is_bug")), bool(form.get("is_feature"))
        d = {"app_name": TEN_APP, "app_version": PHIEN_BAN, "language": "EN" if ngon == "en" else "VI",
             "rating": sao, "is_bug": loi, "bug_description": chu("bug_description") if loi else "",
             "bug_images": [], "is_feature": moi, "feature_description": chu("feature_description") if moi else "",
             "feature_images": [], "additional_note": chu("additional_note"), "contact_info": chu("contact_info")}
        ds = [(khoa, p) for khoa, bat in (("bug_images", loi), ("feature_images", moi)) if bat
              for p in (form.get(khoa) or [])[:3]]
        he_thong.bat_dau("nen", len(ds))
        for khoa, p in ds:
            he_thong.cap_nhat(Path(p).name)
            d[khoa].append(nen_anh(p))
            he_thong.cap_nhat(them=1)
        than = _DemGui(json.dumps(d).encode("utf-8"))
        d = None  # trả lại RAM của chuỗi Base64
        dai = len(than.getbuffer())
        he_thong.bat_dau("gui", dai)
        yc = urllib.request.Request(URL, data=than, method="POST",
                                    headers={"Content-Type": "application/json", "Content-Length": str(dai)})
        with urllib.request.urlopen(yc, timeout=90) as r:
            tra = r.read(65536).decode("utf-8", "replace").strip()
        if tra.startswith("<"):  # trang lỗi hoặc trang đăng nhập của Google
            return "ph_loi"
        try:
            kq = json.loads(tra)
            if isinstance(kq, dict) and (kq.get("success") is False or str(kq.get("status", "")).lower() == "error"):
                return "ph_loi"
        except ValueError:
            pass
        return None
    except (OSError, ValueError, KeyError, Image.DecompressionBombError):
        return "ph_loi"
    finally:
        if than:
            than.close()
        d = than = None
        gc.collect()
