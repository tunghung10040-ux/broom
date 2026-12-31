"""Cập nhật qua GitHub: kiểm tra mỗi 72 giờ, tải theo luồng vào %TEMP%, cài im lặng."""
import base64
import gc
import hashlib
import json
import os
import shutil
import zipfile
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

PHIEN_BAN = "1.0"  # phải khớp AppVersion trong broom.iss
# SỬA: đường dẫn "raw" của version.json trong kho GitHub của bạn
URL_PHIEN_BAN = "https://raw.githubusercontent.com/tunghung10040-ux/broom/main/version.json"
MAY_CHU = ("github.com", "raw.githubusercontent.com", "objects.githubusercontent.com",
           "release-assets.githubusercontent.com")
CAI_DAT = Path.home() / ".broom.json"
BA_NGAY = 72 * 3600

TT = {"moi": "", "dang": "", "phan_tram": 0, "con": None, "san_sang": False, "cai": False}
HUY = threading.Event()  # bật khi đóng app để dừng tải
_khoa_cai, _khoa_viec = threading.Lock(), threading.Lock()


def doc_cai():
    try:
        return json.loads(CAI_DAT.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def ghi_cai(**moi):
    """Gộp vào cấu hình cũ; giá trị None nghĩa là xoá khoá."""
    with _khoa_cai:
        d = doc_cai()
        d.update(moi)
        try:
            CAI_DAT.write_text(json.dumps({k: v for k, v in d.items() if v is not None}), encoding="utf-8")
        except OSError:
            pass


def so(v):
    try:
        ds = [int(x) for x in str(v).strip().lstrip("vV").split(".")]
    except ValueError:
        return (0,)
    while len(ds) > 1 and not ds[-1]:
        ds.pop()
    return tuple(ds)


def _doi(**kw):
    TT.update(kw)


def mo_url(url):
    """Chỉ HTTPS và chỉ máy chủ của GitHub, kể cả sau khi chuyển hướng."""
    def hop_le(u):
        p = urlsplit(u)
        return p.scheme == "https" and p.hostname in MAY_CHU
    if not hop_le(url):
        raise ValueError("Địa chỉ không được phép")
    r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Broom"}), timeout=30)
    if not hop_le(r.geturl()):
        r.close()
        raise ValueError("Bị chuyển tới địa chỉ không được phép")
    return r


def bam(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for khoi in iter(lambda: f.read(1 << 20), b""):
            h.update(khoi)
    return h.hexdigest()


def kiem_tra(thu_cong=False):
    """Trả về 'moi', 'moi_nhat', 'chua_den_han' hoặc 'loi'."""
    cai = doc_cai()
    if not thu_cong and time.time() - cai.get("lan_kiem_tra", 0) < BA_NGAY:
        return "chua_den_han"
    try:
        with mo_url(URL_PHIEN_BAN) as r:
            d = json.loads(r.read(65536).decode("utf-8-sig"))
        ban, gap, url = str(d["version"]), d["is_critical"] is True, str(d["download_url"])
    except Exception:  # mất mạng hoặc file sai: không ghi mốc, lần sau thử lại
        return "loi"
    ghi_cai(lan_kiem_tra=time.time())
    if so(ban) <= so(PHIEN_BAN):
        ghi_cai(moi=None)
        _doi(moi="")
        return "moi_nhat"
    info = {"ban": ban, "gap": gap, "url": url, "sha256": str(d.get("sha256", "")).lower()}
    ghi_cai(moi=info)
    _doi(moi=ban)
    if gap and da_cai_dat():
        threading.Thread(target=tai, daemon=True).start()
    return "moi"


def tai():
    """Tải theo từng khối xuống đĩa. True nếu bộ cài đã sẵn sàng."""
    if not _khoa_viec.acquire(blocking=False):
        return False
    tam = None
    try:
        cai = doc_cai()
        info = cai["moi"]
        cho = cai.get("cho")
        if cho and cho["ban"] == info["ban"] and Path(cho["tep"]).is_file():
            _doi(san_sang=True, cai=TT["cai"] or info["gap"])
            return True
        thu_muc = Path(tempfile.gettempdir()) / "BroomUpdate"
        thu_muc.mkdir(exist_ok=True)
        dich = thu_muc / f"Broom-Setup-{'.'.join(map(str, so(info['ban'])))}.exe"
        tam = dich.with_suffix(".part")
        h, da, moc = hashlib.sha256(), 0, time.time()
        _doi(dang="tai", phan_tram=0, con=None)
        with mo_url(info["url"]) as r, open(tam, "wb") as f:
            tong = int(r.headers.get("Content-Length") or 0)
            for khoi in iter(lambda: r.read(256 * 1024), b""):
                if HUY.is_set():
                    raise InterruptedError
                f.write(khoi)
                h.update(khoi)
                da += len(khoi)
                if tong:
                    TT.update(phan_tram=da * 100 // tong, con=round((tong - da) * (time.time() - moc) / da))
        if (tong and da != tong) or (info["sha256"] and h.hexdigest() != info["sha256"]):
            raise ValueError("File tải về không đúng")
        goi = dich.with_suffix(".zip")
        os.replace(tam, goi)
        try:  # lấy đúng một bộ cài trong file zip, ghi vào đường dẫn do app đặt
            with zipfile.ZipFile(goi) as z:
                ben_trong = [n for n in z.namelist() if n.lower().endswith(".exe")]
                if len(ben_trong) != 1:
                    raise ValueError("File zip phải chứa đúng một bộ cài .exe")
                with z.open(ben_trong[0]) as nguon, open(tam, "wb") as ra:
                    shutil.copyfileobj(nguon, ra)
            os.replace(tam, dich)
        finally:
            goi.unlink(missing_ok=True)
        ghi_cai(cho={"tep": str(dich), "ban": info["ban"], "sha": bam(dich), "lan": 0})
        _doi(san_sang=True, cai=TT["cai"] or info["gap"])
        return True
    except Exception:
        _doi(dang="loi")
        return False
    finally:
        if tam and tam.exists():
            tam.unlink(missing_ok=True)
        if TT["dang"] == "tai":
            _doi(dang="")
        _khoa_viec.release()
        gc.collect()


def da_cai_dat():
    """Chỉ bản cài bằng bộ cài mới tự cập nhật được (bản chạy ngay thì không)."""
    return bool(getattr(sys, "frozen", False)) and (Path(sys.executable).parent / "unins000.exe").exists()


def don_luc_mo():
    """Dọn bộ cài đã dùng xong và file tải dở của lần trước."""
    cai = doc_cai()
    cho, moi = cai.get("cho"), cai.get("moi")
    if moi and so(moi["ban"]) <= so(PHIEN_BAN):
        ghi_cai(moi=None)
        moi = None
    if cho and (so(cho["ban"]) <= so(PHIEN_BAN) or not Path(cho["tep"]).is_file() or cho["lan"] >= 2):
        Path(cho["tep"]).unlink(missing_ok=True)
        ghi_cai(cho=None)
    for f in (Path(tempfile.gettempdir()) / "BroomUpdate").glob("*.part"):
        f.unlink(missing_ok=True)
    TT.update(moi=moi["ban"] if moi else "", san_sang=bool(doc_cai().get("cho")),
              cai=bool(moi and moi["gap"]))


def khi_thoat():
    """Gọi sau khi cửa sổ đã đóng. Tải chưa xong thì huỷ, không chờ."""
    HUY.set()
    cho = doc_cai().get("cho")
    if TT["san_sang"] and TT["cai"] and da_cai_dat() and cho and bam(cho["tep"]) == cho["sha"]:
        ghi_cai(cho=dict(cho, lan=cho["lan"] + 1))
        tep = cho["tep"].replace("'", "''")
        lenh = (f"Wait-Process -Id {os.getpid()},{os.getppid()} -ErrorAction SilentlyContinue; "
                f"Start-Process -FilePath '{tep}' -ArgumentList '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART' -Wait; "
                f"Remove-Item -LiteralPath '{tep}' -Force")
        subprocess.Popen(["powershell", "-NoProfile", "-EncodedCommand",
                          base64.b64encode(lenh.encode("utf-16-le")).decode()],
                         cwd=tempfile.gettempdir(), creationflags=subprocess.CREATE_NO_WINDOW,
                         env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"))
        return
    if _khoa_viec.acquire(timeout=1):  # đợi tối đa 1 giây để luồng tải xoá file dở
        _khoa_viec.release()


def chay_nen(dung):
    """Luồng nền: mỗi giờ xem đã đủ 72 giờ chưa."""
    while not dung.wait(10):
        kiem_tra()
        moi = doc_cai().get("moi")
        if moi and moi["gap"] and da_cai_dat() and not TT["san_sang"]:
            tai()
        if dung.wait(3590):
            break
