"""Khởi động cùng Windows, dọn Windows, dung lượng app chat, lịch sử dọn dẹp."""
import base64
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path

LICH_SU = Path.home() / ".broom_lich_su.json"
KHOA = r"Software\Microsoft\Windows\CurrentVersion"


# ---------- tiến độ: một chỗ cho giao diện đọc ----------
TT = {}


def bat_dau(buoc, tong=0, khoa=None, mac_dinh=0):
    """khoa: tên thao tác không đo được %, thời gian được ước theo lần chạy trước."""
    uoc = doc_lich_su().get("tg", {}).get(khoa, mac_dinh) if khoa else 0
    TT.clear()
    TT.update(buoc=buoc, tong=tong, xong=0, khoa=khoa, uoc=uoc, luc=time.time(),
              dong=[], toi_uu=None, byte=None)


def cap_nhat(dong=None, them=0, **so):
    if dong is not None:
        TT["dong"] = (TT.get("dong", []) + [str(dong)])[-10:]
    TT["xong"] = TT.get("xong", 0) + them
    TT.update(so)


def ket_thuc():
    """Nhớ thời gian đã mất để lần sau ước sát hơn."""
    if TT.get("khoa"):
        d = doc_lich_su()
        d.setdefault("tg", {})[TT["khoa"]] = round(time.time() - TT["luc"], 1)
        _luu(d)


def xem():
    return dict(TT, da=time.time() - TT.get("luc", time.time()))


def _luu(d):
    try:
        LICH_SU.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


# ---------- lịch sử ----------
def doc_lich_su():
    try:
        return json.loads(LICH_SU.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"tong": 0, "muc": []}


def ghi(viec, chu, byte=0):
    """byte chỉ tính phần thật sự được giải phóng."""
    d = doc_lich_su()
    d["tong"] += max(0, byte)
    d["muc"] = ([{"luc": time.strftime("%d/%m/%Y %H:%M"), "viec": viec, "chu": chu, "byte": byte}] + d["muc"])[:100]
    _luu(d)


# ---------- PowerShell ----------
def _chuoi(s):
    return "'" + str(s).replace("'", "''") + "'"


def _ma_hoa(lenh):
    return base64.b64encode(lenh.encode("utf-16-le")).decode()


def ps(lenh):
    return subprocess.run(["powershell", "-NoProfile", "-EncodedCommand", _ma_hoa(lenh)], capture_output=True)


def ps_admin(lenh):
    """Chạy với quyền Admin (Windows sẽ hỏi). True nếu thành công."""
    ngoai = ("try{$p=Start-Process powershell -Verb RunAs -WindowStyle Hidden -Wait -PassThru "
             f"-ArgumentList '-NoProfile -EncodedCommand {_ma_hoa(lenh)}'; exit $p.ExitCode}}catch{{exit 1}}")
    return ps(ngoai).returncode in (0, 3010)


# ---------- khởi động cùng Windows ----------
# từ khoá: (khuyên: giu | tat | tuy, tiếng Việt, tiếng Anh)
GIAI_THICH = {
    "unikey": ("giu", "Bộ gõ tiếng Việt. Giữ lại nếu bạn hay gõ tiếng Việt.", "Vietnamese keyboard. Keep if you type Vietnamese."),
    "evkey": ("giu", "Bộ gõ tiếng Việt. Giữ lại nếu bạn hay gõ tiếng Việt.", "Vietnamese keyboard. Keep if you type Vietnamese."),
    "securityhealth": ("giu", "Biểu tượng bảo mật của Windows. Nên giữ.", "Windows Security icon. Keep it."),
    "realtek": ("giu", "Trình điều khiển âm thanh. Nên giữ.", "Audio driver. Keep it."),
    "rtkaud": ("giu", "Trình điều khiển âm thanh. Nên giữ.", "Audio driver. Keep it."),
    "nvidia": ("tuy", "Phần mềm của card màn hình NVIDIA.", "NVIDIA graphics software."),
    "zalo": ("tat", "Tự mở Zalo khi bật máy. Tắt được nếu ít dùng trên máy tính.", "Opens Zalo at sign-in. Turn off if rarely used."),
    "onedrive": ("tuy", "Đồng bộ file lên đám mây. Tắt thì file ngừng đồng bộ.", "Cloud sync. Files stop syncing if off."),
    "googleupdate": ("tuy", "Cập nhật Chrome. Tắt thì trình duyệt có thể cũ đi, kém an toàn.", "Chrome updater. Off means an older, less safe browser."),
    "edgeupdate": ("tuy", "Cập nhật Microsoft Edge. Nên để bật cho an toàn.", "Edge updater. Better left on for safety."),
    "adobe": ("tuy", "Cập nhật hoặc hỗ trợ phần mềm Adobe.", "Adobe updater or helper."),
    "teams": ("tat", "Tự mở Microsoft Teams. Tắt được nếu không cần ngay.", "Opens Teams at sign-in."),
    "steam": ("tat", "Tự mở Steam. Tắt được.", "Opens Steam at sign-in."),
    "discord": ("tat", "Tự mở Discord. Tắt được.", "Opens Discord at sign-in."),
    "spotify": ("tat", "Tự mở Spotify. Tắt được.", "Opens Spotify at sign-in."),
}
_DS = []


def _trang_thai(winreg, goc, nhanh, ten):
    try:
        with winreg.OpenKey(goc, rf"{KHOA}\Explorer\StartupApproved\{nhanh}") as k:
            return not winreg.QueryValueEx(k, ten)[0][0] & 1
    except (OSError, IndexError, TypeError):
        return True


def ds_khoi_dong():
    _DS.clear()
    bat_dau("tra", 6)
    if os.name != "nt":
        return []
    import winreg
    nguon = [(winreg.HKEY_CURRENT_USER, rf"{KHOA}\Run", "Run", "HKCU"),
             (winreg.HKEY_LOCAL_MACHINE, rf"{KHOA}\Run", "Run", "HKLM"),
             (winreg.HKEY_LOCAL_MACHINE, r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run", "Run32", "HKLM")]
    for goc, khoa, nhanh, o in nguon:
        cap_nhat(rf"{o}\{khoa}", them=1)
        try:
            with winreg.OpenKey(goc, khoa) as k:
                for i in range(winreg.QueryInfoKey(k)[1]):
                    ten, lenh, _ = winreg.EnumValue(k, i)
                    _DS.append(dict(ten=ten, lenh=str(lenh), o=o, nhanh=nhanh, bat=_trang_thai(winreg, goc, nhanh, ten)))
        except OSError:
            pass
    for bien, o, goc in (("APPDATA", "HKCU", winreg.HKEY_CURRENT_USER), ("PROGRAMDATA", "HKLM", winreg.HKEY_LOCAL_MACHINE)):
        thu_muc = Path(os.environ.get(bien, "")) / "Microsoft/Windows/Start Menu/Programs/Startup"
        cap_nhat(thu_muc, them=1)
        for f in thu_muc.glob("*") if thu_muc.is_dir() else []:
            if f.name.lower() != "desktop.ini":
                _DS.append(dict(ten=f.name, lenh=str(f), o=o, nhanh="StartupFolder",
                                bat=_trang_thai(winreg, goc, "StartupFolder", f.name)))
    cap_nhat("Task Scheduler")
    r = ps("[Console]::OutputEncoding=[Text.Encoding]::UTF8; @(Get-ScheduledTask | ?{$_.TaskPath -notlike "
           "'\\Microsoft\\*'} | %{[pscustomobject]@{ten=$_.TaskName;duong=$_.TaskPath;bat=($_.State -ne "
           "'Disabled');lenh=($_.Actions.Execute -join ' ')}}) | ConvertTo-Json -Compress")
    try:
        tac_vu = json.loads(r.stdout.decode("utf-8-sig") or "[]")
        for t in tac_vu if isinstance(tac_vu, list) else [tac_vu]:
            _DS.append(dict(t, nhanh="task"))
    except ValueError:
        pass
    ra = []
    bat_dau("tra", len(_DS))
    for i, m in enumerate(_DS):
        cap_nhat(m["ten"], them=1)
        tim = f"{m['ten']} {m['lenh']}".lower().replace(" ", "")
        khuyen, vi, en = next((v for k, v in GIAI_THICH.items() if k in tim),
                              ("", "Chưa rõ công dụng. Không chắc thì cứ để nguyên.", "Unknown. If unsure, leave it."))
        ra.append(dict(id=i, ten=m["ten"], lenh=m["lenh"], bat=m["bat"], tac_vu=m["nhanh"] == "task",
                       khuyen=khuyen, vi=vi, en=en))
        cap_nhat(toi_uu=sum(x["khuyen"] == "tat" and x["bat"] for x in ra))
    return ra


def dat_khoi_dong(i, bat):
    """Tắt hoặc bật, không xoá. Cùng cách Task Manager làm nên hai bên khớp nhau."""
    m = _DS[i]
    bat_dau("xu_ly", khoa="khoi_dong", mac_dinh=5)
    cap_nhat(m["ten"])
    if m["nhanh"] == "task":
        lenh = (f"try{{{'Enable' if bat else 'Disable'}-ScheduledTask -TaskName {_chuoi(m['ten'])} "
                f"-TaskPath {_chuoi(m['duong'])} -ErrorAction Stop|Out-Null; exit 0}}catch{{exit 1}}")
        ok = ps(lenh).returncode == 0 or ps_admin(lenh)
    else:
        p = _chuoi(rf"{m['o']}:\{KHOA}\Explorer\StartupApproved\{m['nhanh']}")
        lenh = (f"try{{if(!(Test-Path {p})){{New-Item {p} -Force|Out-Null}}; New-ItemProperty -LiteralPath {p} "
                f"-Name {_chuoi(m['ten'])} -PropertyType Binary -Value ([byte[]]({2 if bat else 3},0,0,0,0,0,0,0,0,0,0,0)) "
                "-Force -ErrorAction Stop|Out-Null; exit 0}catch{exit 1}")
        ok = ps(lenh).returncode == 0 if m["o"] == "HKCU" else ps_admin(lenh)
    ket_thuc()
    if ok:
        m["bat"] = bat
        ghi("khoi_dong", f"{'ON' if bat else 'OFF'}: {m['ten']}")
    return ok


# ---------- dọn Windows ----------
LENH_DON = {
    "cap_nhat": r"""$chay=@(Get-Service wuauserv,bits | ?{$_.Status -eq 'Running'}); $ma=0
try{Stop-Service wuauserv,bits -Force -ErrorAction Stop
Get-ChildItem "$env:SystemRoot\SoftwareDistribution\Download" -Force | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue}
catch{$ma=1} finally{$chay | Start-Service}; exit $ma""",
    "winsxs": "dism.exe /online /cleanup-image /startcomponentcleanup; exit $LASTEXITCODE",
}


def don_windows(viec):
    """Trả về số byte lấy lại được (ước theo chỗ trống ổ C), hoặc None nếu không chạy được."""
    if os.name != "nt":
        return None
    o = os.environ.get("SystemDrive", "C:") + "\\"
    truoc = shutil.disk_usage(o).free
    bat_dau("xu_ly", khoa=viec, mac_dinh=600 if viec == "winsxs" else 60)
    lenh, nhat_ky = LENH_DON[viec], None
    if viec == "winsxs":  # DISM in ra %, ghi vào file để đọc tiến độ thật
        nhat_ky = Path(tempfile.mkdtemp()) / "dism.txt"
        lenh = lenh.replace("/startcomponentcleanup", f"/startcomponentcleanup > {_chuoi(nhat_ky)}")

    def theo_doi():
        while not het.wait(1):
            try:
                chu = nhat_ky.read_bytes().replace(b"\x00", b"").decode("utf-8", "replace")
            except OSError:
                continue
            so = re.findall(r"(\d+(?:[.,]\d+)?)%", chu)
            if so:
                cap_nhat(tong=100, xong=float(so[-1].replace(",", ".")))

    het = threading.Event()
    cap_nhat("DISM /StartComponentCleanup" if nhat_ky else "SoftwareDistribution\\Download")
    if nhat_ky:
        threading.Thread(target=theo_doi, daemon=True).start()
    ok = ps_admin(lenh)
    het.set()
    if not ok:
        return None
    ket_thuc()
    them = max(0, shutil.disk_usage(o).free - truoc)
    ghi(viec, "OK", them)
    return them


# ---------- app chat: chỉ đo, không xoá ----------
def app_chat():
    nha = Path.home()
    ds = [("Zalo", nha / "AppData/Roaming/ZaloData"), ("Zalo", nha / "AppData/Local/ZaloPC"),
          ("Telegram", nha / "AppData/Roaming/Telegram Desktop")]
    ds.append(("Windows Update", Path(os.environ.get("SystemRoot", "C:/Windows")) / "SoftwareDistribution/Download"))
    bat_dau("dem")
    file = []
    for ten, p in ds:
        for d, _, files in os.walk(p):
            file += [(ten, p, os.path.join(d, f)) for f in files]
            cap_nhat(d, xong=len(file))
    bat_dau("tra", len(file))
    tong, byte_cap_nhat = {}, 0
    for ten, p, f in file:
        try:
            n = os.lstat(f).st_size
        except OSError:
            n = 0
        tong[(ten, str(p))] = tong.get((ten, str(p)), 0) + n
        byte_cap_nhat += n if ten == "Windows Update" else 0
        cap_nhat(f, them=1, byte=byte_cap_nhat)
    return [dict(ten=t, duong=p, byte=n) for (t, p), n in tong.items()]
