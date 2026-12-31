"""Gỡ app thừa và giảm thu thập dữ liệu. Chỉ làm những mục có trong danh sách dưới đây."""
import fnmatch
import json
import os
from pathlib import Path

import he_thong
from he_thong import _chuoi, ghi, ps, ps_admin

SO_HOAN_TAC = Path.home() / ".broom_hoan_tac.json"
# id: (mức, tên, mẫu tên gói, mất gì (Việt), mất gì (Anh))
APP = {
    "candy": ("xanh", "Candy Crush", "king.com.CandyCrush*", "Trò chơi cài sẵn. Mất dữ liệu chơi chưa đồng bộ.", "Preinstalled game. Unsynced progress is lost."),
    "tiktok": ("xanh", "TikTok", "BytedancePte.Ltd.TikTok", "App cài sẵn, vẫn dùng được trên web.", "Still available on the web."),
    "news": ("xanh", "Microsoft News", "Microsoft.BingNews", "App tin tức.", "News app."),
    "tips": ("xanh", "Get Started / Tips", "Microsoft.Getstarted", "App mẹo dùng Windows.", "Windows tips app."),
    "feedback": ("xanh", "Feedback Hub", "Microsoft.WindowsFeedbackHub", "Nơi gửi góp ý cho Microsoft.", "For sending feedback to Microsoft."),
    "gamebar": ("vang", "Xbox Game Bar", "Microsoft.XboxGamingOverlay", "Mất quay màn hình bằng Win+G, vài game cần nó.", "Lose Win+G recording; some games need it."),
    "copilot": ("vang", "Copilot", "Microsoft.Copilot", "Mất trợ lý Copilot.", "Lose the Copilot assistant."),
    "phone": ("vang", "Phone Link", "Microsoft.YourPhone", "Mất kết nối điện thoại với máy tính.", "Lose phone linking."),
    "clipchamp": ("vang", "Clipchamp", "Clipchamp.Clipchamp", "Mất app dựng video; dự án trên máy có thể mất.", "Video editor; local projects may be lost."),
}
CV = r"Software\Microsoft\Windows\CurrentVersion"
# id: (mức, tên Việt, tên Anh, gốc, khoá, giá trị, đặt thành)
RIENG_TU = {
    "quangcao": ("xanh", "Tắt mã quảng cáo", "Turn off advertising ID", "HKCU", CV + r"\AdvertisingInfo", "Enabled", 0),
    "goiy": ("xanh", "Tắt gợi ý dựa trên dữ liệu chẩn đoán", "Turn off tailored experiences", "HKCU", CV + r"\Privacy", "TailoredExperiencesWithDiagnosticDataEnabled", 0),
    "meo": ("xanh", "Tắt mẹo và gợi ý của Windows", "Turn off Windows tips", "HKCU", CV + r"\ContentDeliveryManager", "SubscribedContent-338389Enabled", 0),
    "chandoan": ("vang", "Chỉ gửi dữ liệu chẩn đoán bắt buộc", "Send only required diagnostic data", "HKLM", r"SOFTWARE\Policies\Microsoft\Windows\DataCollection", "AllowTelemetry", 1),
}
KHOA_CUNG = ["Microsoft Edge WebView2", "Windows Defender", "Microsoft Store"]


def _doc_so():
    try:
        return json.loads(SO_HOAN_TAC.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


def _ghi_so(so):
    SO_HOAN_TAC.write_text(json.dumps(so, ensure_ascii=False), encoding="utf-8")


def _gia_tri(goc, khoa, ten):
    """(giá trị, kiểu) hiện tại, hoặc None nếu chưa có."""
    import winreg
    try:
        with winreg.OpenKey(getattr(winreg, {"HKCU": "HKEY_CURRENT_USER", "HKLM": "HKEY_LOCAL_MACHINE"}[goc]), khoa) as k:
            v, kieu = winreg.QueryValueEx(k, ten)
            return [v, kieu]
    except FileNotFoundError:
        return None


def danh_sach():
    co, ra, tong = {}, [], 0
    he_thong.bat_dau("tra", khoa="ds_app", mac_dinh=8)
    he_thong.cap_nhat("Get-AppxPackage")
    if os.name == "nt":
        ket = ps("[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-AppxPackage | "
                 "%{$_.Name+'|'+$_.InstallLocation}").stdout.decode("utf-8", "replace")
        co = dict(d.strip().split("|", 1) for d in ket.splitlines() if "|" in d)
    he_thong.ket_thuc()
    he_thong.bat_dau("tra", len(co))
    for x, noi in co.items():
        he_thong.cap_nhat(x, them=1)
        for i, (m, ten, mau, vi, en) in APP.items():
            if fnmatch.fnmatch(x, mau):
                n = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(noi) for f in fs) if noi else 0
                tong += n
                ra.append(dict(id=i, muc=m, vi=ten, en=ten, mo_vi=vi, mo_en=en))
                he_thong.cap_nhat(toi_uu=len(ra), byte=tong)
    so = _doc_so()
    if os.name == "nt":
        for i, (m, vi, en, goc, khoa, ten, moi) in RIENG_TU.items():
            cu = _gia_tri(goc, khoa, ten)
            if not cu or cu[0] != moi:
                ra.append(dict(id=i, muc=m, vi=vi, en=en, mo_vi="Hoàn tác được.", mo_en="Can be undone."))
    da_doi = [dict(id=i, vi=(RIENG_TU[i][1] if i in RIENG_TU else APP[i][1]),
                   en=(RIENG_TU[i][2] if i in RIENG_TU else APP[i][1]), app=i in APP)
              for i in so if i in APP or i in RIENG_TU]
    return {"muc": ra, "khoa": KHOA_CUNG, "da_doi": da_doi}


def xem_truoc(ds):
    """Đúng những gì sẽ chạy, không thay đổi gì."""
    ra = []
    for i in ds:
        if i in APP:
            ra.append(f"Remove-AppxPackage: {APP[i][2]}")
        elif i in RIENG_TU:
            goc, khoa, ten, moi = RIENG_TU[i][3:]
            ra.append(f"Registry: {goc}\\{khoa}\\{ten} = {moi}")
    return ra


def diem_khoi_phuc():
    he_thong.bat_dau("kp", khoa="kp", mac_dinh=60)
    he_thong.cap_nhat("Checkpoint-Computer")
    ok = os.name == "nt" and ps_admin(
        "try{Checkpoint-Computer -Description 'Broom' -RestorePointType MODIFY_SETTINGS "
        "-ErrorAction Stop -WarningAction Stop; exit 0}catch{exit 1}")
    he_thong.ket_thuc()
    return ok


def _dat_registry(goc, khoa, ten, gia_tri, kieu=4):
    """gia_tri=None nghĩa là xoá giá trị (trả về như chưa từng có)."""
    p = _chuoi(f"{goc}:\\{khoa}")
    if gia_tri is None:
        lenh = f"Remove-ItemProperty -LiteralPath {p} -Name {_chuoi(ten)} -ErrorAction Stop"
    else:
        loai = {1: "String", 2: "ExpandString", 4: "DWord", 11: "QWord"}[kieu]
        v = int(gia_tri) if kieu in (4, 11) else _chuoi(gia_tri)
        lenh = (f"if(!(Test-Path {p})){{New-Item {p} -Force|Out-Null}}; New-ItemProperty -LiteralPath {p} "
                f"-Name {_chuoi(ten)} -PropertyType {loai} -Value {v} -Force -ErrorAction Stop|Out-Null")
    lenh = f"try{{{lenh}; exit 0}}catch{{exit 1}}"
    return ps(lenh).returncode == 0 if goc == "HKCU" else ps_admin(lenh)


def chay(ds):
    """Trả về danh sách id không làm được."""
    loi = []
    he_thong.bat_dau("xu_ly", len(ds), khoa=f"go{len(ds)}", mac_dinh=12 * len(ds))
    for so_xong, i in enumerate(ds):
        for dong in xem_truoc([i]):
            he_thong.cap_nhat(dong, xong=so_xong)
        so = _doc_so()  # sổ hỏng thì dừng, không sửa gì
        if i in APP:
            ok = ps(f"try{{Get-AppxPackage -Name {_chuoi(APP[i][2])} | Remove-AppxPackage -ErrorAction Stop; "
                    "exit 0}catch{exit 1}").returncode == 0
            if ok:
                so[i] = True
                _ghi_so(so)
        elif i in RIENG_TU:
            goc, khoa, ten, moi = RIENG_TU[i][3:]
            da_co = i in so
            if not da_co:  # ghi giá trị gốc TRƯỚC khi sửa
                so[i] = _gia_tri(goc, khoa, ten)
                _ghi_so(so)
            ok = _dat_registry(goc, khoa, ten, moi)
            if not ok and not da_co:
                del so[i]
                _ghi_so(so)
        else:
            continue
        if ok:
            ghi("go", f"OK: {i}")
        else:
            loi.append(i)
    he_thong.ket_thuc()
    return loi


def hoan_tac(i):
    so = _doc_so()
    if i not in so:
        return False
    if i in APP:  # app đã gỡ phải cài lại từ Microsoft Store
        os.startfile(f"ms-windows-store://search/?query={APP[i][1].replace(' ', '%20')}")
        return True
    goc, khoa, ten = RIENG_TU[i][3:6]
    he_thong.bat_dau("xu_ly", khoa="hoan_tac", mac_dinh=5)
    he_thong.cap_nhat(f"{goc}\\{khoa}\\{ten}")
    cu = so[i]
    ok = _dat_registry(goc, khoa, ten, *(cu or [None]))
    if ok:
        del so[i]
        _ghi_so(so)
        ghi("go", f"UNDO: {i}")
    return ok
