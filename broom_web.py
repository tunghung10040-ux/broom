"""Broom, giao diện web. pip install pywebview pillow  rồi  python broom_web.py"""
import base64
import contextlib
import functools
import gc
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import webview

import an_toan
import cap_nhat
import phan_hoi
import don_sau
import he_thong
from ngon_ngu import CHU, dich

GOC = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
CAI_DAT = Path.home() / ".broom.json"
BAO_CAO = Path.home() / "bao_cao_don_sau.txt"

if os.name == "nt":  # không để cửa sổ đen của ffmpeg/git/powershell nhấp nháy
    subprocess.run = functools.partial(
        subprocess.run, creationflags=subprocess.CREATE_NO_WINDOW, stdin=subprocess.DEVNULL)


def thu_muc_windows(ten, mac_dinh):
    try:
        import winreg
        khoa = r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, khoa) as k:
            return Path(os.path.expandvars(winreg.QueryValueEx(k, ten)[0]))
    except (ImportError, OSError):
        return Path.home() / mac_dinh


def goi_y():
    nha = Path.home()
    tai = ("tai", thu_muc_windows("{374DE290-123F-4565-9164-39C4925E467B}", "Downloads"))
    tl = thu_muc_windows("Personal", "Documents")
    ds = {"chung": [tai, ("anh", thu_muc_windows("My Pictures", "Pictures")),
                    ("video", thu_muc_windows("My Video", "Videos")),
                    ("man_hinh", thu_muc_windows("Desktop", "Desktop")), ("tai_lieu", tl)],
          "dia": [("o_c", Path("C:/")), ("nha", nha), tai, ("tam", Path(tempfile.gettempdir()))],
          "rac": [("Projects", nha / "Projects"), ("Visual Studio", nha / "source" / "repos"),
                  ("GitHub", tl / "GitHub"), ("dev", nha / "dev")]}
    return {k: [(t, str(p)) for t, p in v if p.is_dir()] for k, v in ds.items()}


def anh(ten):
    p = GOC / ten
    return "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode() if p.exists() else ""


class Api:
    """Các hàm trang web gọi được. Thuộc tính bắt đầu bằng _ không lộ ra ngoài."""

    def __init__(self):
        self._cua_so = None
        self._chay = False
        self._hoi = self._moi = self._tra = None
        self._cho = threading.Event()
        self._trang, self._tho, self._ket, self._phien = "", "", "", 0

    def khoi_tao(self):
        try:
            cai = json.loads(CAI_DAT.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            cai = {}
        return {"chu": CHU, "goi_y": goi_y(), "logo": anh("icon.png"), "kaisa": anh("kaisa.png"),
                "ngon": cai.get("ngon", "vi"), "che_do": cai.get("che_do", "system")}

    def luu(self, ngon, che_do):
        cap_nhat.ghi_cai(ngon=ngon, che_do=che_do)

    def chon_thu_muc(self):
        loai = webview.FileDialog.FOLDER if hasattr(webview, "FileDialog") else webview.FOLDER_DIALOG
        kq = self._cua_so.create_file_dialog(loai)
        return str(Path(kq[0])) if kq else None

    def chay(self, trang, thu_muc, gia_tri, thung_rac, dong_y=False):
        if self._chay:
            return {}
        goc = [Path(p).resolve() for p in thu_muc]
        if not goc or not all(g.is_dir() for g in goc):
            return {"loi": "can_thu_muc"}
        if trang == "rac":
            if type(gia_tri) is not int or not 0 <= gia_tri <= 99999:
                return {"loi": "g_sai"}
            if gia_tri == 0 and not dong_y:
                return {"hoi_lai": "hoi_tat_ca"}
        if trang == "trung" and not dong_y and any(don_sau.goc_nguy_hiem(g) for g in goc):
            return {"hoi_lai": "canh_bao_he_thong"}
        viec = {"trung": lambda: don_sau.lenh_trung(goc, gia_tri),
                "dia": lambda: don_sau.lenh_dia(goc[0], gia_tri),
                "rac": lambda: don_sau.lenh_rac(goc, gia_tri, bool(thung_rac)),
                "bo_trung": lambda: don_sau.lenh_bo_trung(goc),
                "undo": lambda: don_sau.lenh_undo(goc)}[trang]
        self._trang = "trung" if trang == "bo_trung" else trang
        self._tho, self._ket, self._moi, self._hoi, self._chay = "", "", None, None, True
        self._phien += 1
        don_sau.DUNG.clear()
        don_sau.KET_QUA.clear()
        don_sau.THONG_KE.clear()
        self._viec = trang
        if trang == "dia":
            don_sau.BAN_DO.clear()
        don_sau.TIEN_DO = self._tien_do
        don_sau.hoi = self._hoi_nguoi_dung
        threading.Thread(target=self._lam, args=(viec,), daemon=True).start()
        return {}

    def _tien_do(self, *muc):
        self._moi = muc

    def write(self, s):  # nhận chữ don_sau in ra
        self._tho += s
        return len(s)

    def flush(self):
        pass

    def _lam(self, viec):
        bat_dau, self._ket = time.time(), ""
        ket = "xong"
        try:
            with contextlib.redirect_stdout(self), contextlib.redirect_stderr(self):
                viec()
            if self._trang == "dia" and BAO_CAO.exists() and BAO_CAO.stat().st_mtime >= bat_dau - 2:
                self._tho = BAO_CAO.read_text(encoding="utf-8")
        except don_sau.DaDung:
            ket, self._tho = "da_dung", ""
        except Exception as e:
            ket = "co_loi"
            self._tho += f"\n{type(e).__name__}: {e}\n"
        dong = [d for d in self._tho.split("\n") if d.strip()]
        giai_phong = don_sau.KET_QUA.get("giai_phong", 0)
        if ket == "xong" and self._viec != "dia" and dong:
            he_thong.ghi(self._viec, dong[-1], giai_phong)
        self._ket, self._chay = ket, False
        self._phien += 1

    def _hoi_nguoi_dung(self, cau, dap_an):
        self._cho.clear()
        self._hoi = (cau.strip(), dap_an == "xoa")
        self._phien += 1
        self._cho.wait()
        return self._tra

    def tra_loi(self, dong_y):
        if self._hoi:
            self._tra, self._hoi = bool(dong_y), None
            self._cho.set()

    def dung(self):
        don_sau.DUNG.set()

    def trang_thai(self, da_co, ngon):
        en = ngon == "en"
        kq = {"chay": self._chay, "trang": self._trang, "ket": self._ket, "phien": self._phien,
              "tien": self._moi, "hoi": None, "so": dict(don_sau.THONG_KE)}
        if self._hoi:
            kq["hoi"] = {"cau": dich(self._hoi[0], en), "xoa": self._hoi[1]}
        if da_co != f"{self._phien}{ngon}":
            kq["chu"] = "\n".join(dich(d, en) for d in self._tho.split("\n"))
        return kq

    def cap_nhat_tt(self):
        return dict(cap_nhat.TT, ban=cap_nhat.PHIEN_BAN, da_cai=cap_nhat.da_cai_dat())

    def kiem_cap_nhat(self):
        return cap_nhat.kiem_tra(thu_cong=True)

    def cap_nhat_ngay(self):  # pywebview chạy ở luồng riêng nên không đơ giao diện
        cap_nhat.TT["cai"] = True
        return cap_nhat.tai()

    def dong_app(self):
        if not self._chay:
            self._cua_so.destroy()

    def chon_anh(self):
        loai = webview.FileDialog.OPEN if hasattr(webview, "FileDialog") else webview.OPEN_DIALOG
        kq = self._cua_so.create_file_dialog(loai, allow_multiple=True,
                                             file_types=("Images (*.png;*.jpg;*.jpeg;*.webp)",))
        return [str(p) for p in kq or []]

    def gui_phan_hoi(self, form, ngon):
        return phan_hoi.gui(form, ngon)

    def tien_do(self):
        return he_thong.xem()

    def ban_do(self):
        return don_sau.BAN_DO

    def lich_su(self, ngon):
        d = he_thong.doc_lich_su()
        for m in d["muc"]:
            m["chu"] = dich(m["chu"], ngon == "en")
        return d

    def khoi_dong_ds(self):
        return he_thong.ds_khoi_dong()

    def khoi_dong_dat(self, i, bat):
        return he_thong.dat_khoi_dong(i, bool(bat))

    def don_windows(self, viec):
        if self._chay or viec not in he_thong.LENH_DON:
            return None
        self._chay = True  # chặn đóng cửa sổ giữa chừng
        try:
            return he_thong.don_windows(viec)
        finally:
            self._chay = False

    def app_chat(self):
        return he_thong.app_chat()

    def go_ds(self):
        return an_toan.danh_sach()

    def go_xem(self, ds):
        return an_toan.xem_truoc(ds)

    def _khoa_cua_so(self, ham, *thamso):
        if self._chay:
            return None
        self._chay = True
        try:
            return ham(*thamso)
        finally:
            self._chay = False

    def diem_khoi_phuc(self):
        return self._khoa_cua_so(an_toan.diem_khoi_phuc)

    def go_chay(self, ds):
        return self._khoa_cua_so(an_toan.chay, ds)

    def go_hoan_tac(self, i):
        return self._khoa_cua_so(an_toan.hoan_tac, i)

    def mo_bao_cao(self, ngon):
        if not BAO_CAO.exists():
            return False
        ra = Path.home() / "broom_report.txt"  # bản đã đổi sang ngôn ngữ đang chọn
        dong = BAO_CAO.read_text(encoding="utf-8").split("\n")
        ra.write_text("\n".join(dich(d, ngon == "en") for d in dong), encoding="utf-8-sig")
        if os.name == "nt":
            os.startfile(ra)
        return True


def main():
    if os.name == "nt":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Broom.app")
    cap_nhat.don_luc_mo()
    html = (GOC / "giao_dien.html").read_text(encoding="utf-8")
    for ky, ten in (("__FONT_R__", "Regular"), ("__FONT_B__", "Bold")):
        p = GOC / "fonts" / f"BeVietnamPro-{ten}.ttf"
        html = html.replace(ky, base64.b64encode(p.read_bytes()).decode() if p.exists() else "")
    api = Api()
    api._cua_so = webview.create_window("Broom", html=html, js_api=api, width=1100, height=800,
                                        min_size=(940, 660))
    del html

    def dong():  # đang dời hoặc xoá thì không cho đóng
        if api._chay and not api._hoi:
            don_sau.DUNG.set()
            return False
        return True

    api._cua_so.events.closing += dong
    dung = threading.Event()
    threading.Thread(target=cap_nhat.chay_nen, args=(dung,), daemon=True).start()
    try:
        webview.start()
    finally:
        dung.set()
        cap_nhat.khi_thoat()


if __name__ == "__main__":
    main()
