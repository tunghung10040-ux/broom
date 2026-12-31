"""Kiểm tra & dọn sâu. Mặc định chỉ XEM; muốn thay đổi gì đều hỏi trước.

  python don_sau.py trung  THU_MUC...            file trùng, ảnh/video giống nhau
  python don_sau.py dia    THU_MUC               bản đồ dung lượng, shortcut hỏng, thư mục rỗng, sai đuôi
  python don_sau.py rac    THU_MUC... --ngay 30  node_modules, cache build, file tạm của dự án cũ
  python don_sau.py undo   THU_MUC...            trả lại các file trùng đã chuyển đi

Tuỳ chọn thêm: pip install pillow (ảnh giống nhau); cài ffmpeg (video giống nhau).
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
from collections import defaultdict
from pathlib import Path

CACH_LY = "_file_trung"
LOG = "_nhat_ky_trung.json"
BO_THU_MUC = {".git", ".svn", ".hg", "node_modules", "__pycache__", ".venv", "venv",
              "$recycle.bin", "system volume information", CACH_LY}
ANH = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff"}
VIDEO = {".mp4", ".mov", ".mkv", ".avi", ".webm"}


# ---------- tiến độ và dừng ----------
DUNG = threading.Event()  # giao diện bật cờ này để dừng quét
TIEN_DO = None  # hàm(bước, đường_dẫn, đã_xong, tổng); tổng = 0 là chưa biết


BAN_DO = []  # [(tên, byte)] cho biểu đồ dung lượng
KET_QUA = {}  # số byte đã xoá hẳn
THONG_KE = {}  # số mục và dung lượng có thể tối ưu


class DaDung(Exception):
    pass


def bao(buoc, p="", xong=0, tong=0):
    if DUNG.is_set():
        raise DaDung
    if TIEN_DO:
        TIEN_DO(buoc, str(p), xong, tong)


def dem(goc, bo=frozenset(), thu_muc=False):
    """Đếm nhanh số file (hoặc thư mục) để tính phần trăm."""
    n = 0
    for d, _, files in duyet(goc, bo):
        n += 1 if thu_muc else len(files)
        bao("dem", d, n)
    return n


def nen_soi(d, goc):
    """Có soi sai đuôi trong thư mục này không (bỏ qua thư mục hệ thống)."""
    d, goc = Path(str(d).lower()), Path(str(goc).lower())
    he = [Path(os.environ[k].lower()) for k in
          ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramData") if os.environ.get(k)]
    if any((h == d or h in d.parents) and not (h == goc or h in goc.parents) for h in he):
        return False
    phan = d.relative_to(goc).parts
    if "appdata" in phan:
        return False
    if goc == Path(goc.anchor) and any(goc in h.parents for h in he):  # quét cả ổ Windows
        return phan[:1] == ("users",) and bool({"documents", "downloads", "desktop"} & set(phan))
    return True


# ---------- tiện ích ----------
def cỡ(n):
    for dv in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.1f} {dv}"
        n /= 1024
    return f"{n:.1f} TB"


def la_lien_ket(e):
    """Symlink hoặc junction: không bao giờ đi theo."""
    if e.is_symlink():
        return True
    tag = getattr(e.stat(follow_symlinks=False), "st_reparse_tag", 0)
    return tag in (0xA000000C, 0xA0000003)


def chi_tren_may(st):
    """False với file OneDrive chưa tải về (đọc vào sẽ bị tải xuống)."""
    return not getattr(st, "st_file_attributes", 0) & (0x1000 | 0x400000)


def duyet(goc, bo=frozenset(), loi=None):
    """Sinh (thư_mục, [thư mục con], [file, liên kết]) từ trên xuống."""
    ngan_xep = [str(goc)]
    while ngan_xep:
        if DUNG.is_set():
            raise DaDung
        d = ngan_xep.pop()
        con, file = [], []
        try:
            with os.scandir(d) as it:
                for e in it:
                    if not la_lien_ket(e) and e.is_dir(follow_symlinks=False):
                        if e.name.lower() not in bo:
                            con.append(e)
                    else:
                        file.append(e)
        except OSError:
            if loi is not None:
                loi.append(d)
            continue
        yield d, con, file
        ngan_xep.extend(e.path for e in con)


def hoi(cau, dap_an):
    try:
        return input(cau).strip().lower() == dap_an
    except EOFError:
        return False


# ---------- 1. trùng & giống ----------
def bam(p, gioi_han=None, them=None):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        if gioi_han:
            h.update(f.read(gioi_han))
        else:
            for khoi in iter(lambda: f.read(1 << 20), b""):
                h.update(khoi)
                if them:
                    them(len(khoi))
    return h.hexdigest()


def gom(ds, khoa):
    """Chia nhỏ theo khoá, chỉ giữ nhóm từ 2 file trở lên."""
    nhom = defaultdict(list)
    for p in ds:
        try:
            nhom[khoa(p)].append(p)
        except OSError as e:
            print(f"  Không đọc được {p}: {e}")
    return [g for g in nhom.values() if len(g) > 1]


def uu_tien_giu(p):
    ban_sao = re.search(r"(\(\d+\)|copy|bản sao)$", p.stem.strip(), re.I)
    return (bool(ban_sao), p.stat().st_mtime, len(str(p)))


def thu_thap(cac_goc):
    """{đường dẫn: gốc chứa nó}, bỏ file trùng inode (hard link)."""
    kq, da_thay = {}, set()
    for goc in cac_goc:
        for _, _, files in duyet(goc, BO_THU_MUC):
            for e in files:
                try:
                    if la_lien_ket(e):
                        continue
                    st = os.stat(e.path)
                except OSError:
                    continue
                khoa = (st.st_dev, st.st_ino) if st.st_ino else e.path
                if (not stat.S_ISREG(st.st_mode) or not st.st_size or khoa in da_thay
                        or not chi_tren_may(st) or e.name in (LOG, "_nhat_ky_don.json")):
                    continue
                da_thay.add(khoa)
                bao("liet_ke", e.path, len(kq))
                kq[Path(e.path)] = goc
    return kq


def dhash(anh):
    px = anh.convert("L").resize((9, 8)).tobytes()
    bit = 0
    for y in range(8):
        for x in range(8):
            bit = bit << 1 | (px[y * 9 + x] > px[y * 9 + x + 1])
    return bit


def khac(a, b):
    return bin(a ^ b).count("1")


def anh_giong(ds, nguong):
    try:
        from PIL import Image, ImageOps
    except ImportError:
        print("\n(Bỏ qua ảnh giống nhau: chưa cài pillow)")
        return []
    thong_tin = []
    for i, p in enumerate(ds):
        bao("anh", p, i, len(ds))
        try:
            with Image.open(p) as im:
                im = ImageOps.exif_transpose(im)
                h, (w, c) = dhash(im), im.size
            if 4 <= bin(h).count("1") <= 60:  # ảnh gần trơn một màu dễ khớp nhầm
                thong_tin.append((w * c, p, h, w / c))
        except Exception as e:
            print(f"  Không mở được ảnh {p.name}: {e}")
    thong_tin.sort(key=lambda t: -t[0])  # ảnh nét nhất làm đại diện
    # chia 64 bit thành nguong+1 đoạn: hai hash đủ gần luôn trùng ít nhất 1 đoạn
    n = nguong + 1
    moc = [64 * i // n for i in range(n + 1)]
    doan = lambda h: [(i, h >> moc[i] & ((1 << (moc[i + 1] - moc[i])) - 1)) for i in range(n)]
    chi_muc, nhom = defaultdict(set), []
    for _, p, h, ti_le in thong_tin:
        ung_vien = sorted(set().union(*(chi_muc[k] for k in doan(h))))
        for i in ung_vien:
            h2, ti_le2, g = nhom[i]
            if khac(h, h2) <= nguong and abs(ti_le - ti_le2) / ti_le2 < 0.03:
                g.append(p)
                break
        else:
            for k in doan(h):
                chi_muc[k].add(len(nhom))
            nhom.append((h, ti_le, [p]))
    return [g for _, _, g in nhom if len(g) > 1]


def van_tay_video(p):
    """(thời lượng, [hash 3 khung hình]) hoặc None."""
    try:
        dai = float(subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
            capture_output=True, check=True, timeout=60).stdout)
        hs = []
        for t in (0.2, 0.5, 0.8):
            px = subprocess.run(
                ["ffmpeg", "-v", "error", "-ss", str(dai * t), "-i", str(p), "-frames:v", "1",
                 "-vf", "scale=9:8,format=gray", "-f", "rawvideo", "-"],
                capture_output=True, check=True, timeout=120).stdout
            if len(px) != 72:
                return None
            bit = 0
            for y in range(8):
                for x in range(8):
                    bit = bit << 1 | (px[y * 9 + x] > px[y * 9 + x + 1])
            hs.append(bit)
        return dai, hs
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def video_giong(ds, nguong):
    if not ds:
        return []
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        print("\n(Bỏ qua video giống nhau: chưa có ffmpeg)")
        return []
    nhom = []
    for i, p in enumerate(ds):
        bao("video", p, i, len(ds))
        v = van_tay_video(p)
        if not v:
            continue
        for dai, hs, g in nhom:
            if abs(v[0] - dai) <= max(1, dai * 0.02) and sum(map(khac, v[1], hs)) / 3 <= nguong:
                g.append(p)
                break
        else:
            nhom.append((v[0], v[1], [p]))
    return [g for _, _, g in nhom if len(g) > 1]


def lenh_trung(cac_goc, nguong):
    goc_cua = thu_thap(cac_goc)
    print(f"Đang kiểm tra {len(goc_cua)} file...")
    y_het = []
    cung_co = gom(goc_cua, lambda p: p.stat().st_size)
    so_loc, da_so, i = sum(map(len, cung_co)), 0, 0

    def loc(p):
        nonlocal i
        bao("loc", p, i, so_loc)
        i += 1
        return bam(p, 65536)

    nua = [g2 for g in cung_co for g2 in gom(g, loc)]
    tong_byte = sum(p.stat().st_size for g in nua for p in g)

    def ca_file(p):
        def them(n):
            nonlocal da_so
            da_so += n
            bao("so", p, da_so, tong_byte)
        them(0)
        return bam(p, them=them)

    for g in nua:
        y_het += gom(g, ca_file)
        THONG_KE.update(toi_uu=sum(len(x) - 1 for x in y_het),
                        byte=sum((len(x) - 1) * x[0].stat().st_size for x in y_het))
    y_het = [sorted(g, key=uu_tien_giu) for g in y_het]
    thua = [(p, g[0]) for g in y_het for p in g[1:]]
    for g in y_het:
        print(f"\nGIỮ  {g[0]}  ({cỡ(g[0].stat().st_size)})")
        for p in g[1:]:
            print(f"  trùng  {p}")

    bo = {p for p, _ in thua}
    con = [p for p in goc_cua if p not in bo]
    for ten, ds in (("ẢNH", anh_giong([p for p in con if p.suffix.lower() in ANH], nguong)),
                    ("VIDEO", video_giong([p for p in con if p.suffix.lower() in VIDEO], nguong))):
        for g in ds:
            print(f"\n{ten} GIỐNG NHAU (tự xem rồi quyết, tool không đụng vào):")
            for p in g:
                print(f"  {cỡ(p.stat().st_size):>10}  {p}")

    if not thua:
        print("\nKhông có file y hệt nhau.")
        return
    tong = sum(p.stat().st_size for p, _ in thua)
    if not hoi(f"\nChuyển {len(thua)} file y hệt ({cỡ(tong)}) vào {CACH_LY}? (y/n): ", "y"):
        print("Chưa có gì thay đổi.")
        return
    so = 0
    for i, (p, _) in enumerate(thua):
        if TIEN_DO:
            TIEN_DO("xu_ly", str(p), i, len(thua))
        goc = goc_cua[p]
        dich = goc / CACH_LY / p.relative_to(goc)
        log = goc / LOG
        try:
            dich.parent.mkdir(parents=True, exist_ok=True)
            i = 1
            while dich.exists():
                dich = dich.with_name(f"{p.stem} ({i}){p.suffix}")
                i += 1
            ds = json.loads(log.read_text(encoding="utf-8")) if log.exists() else []
            ds.append([str(p), str(dich)])
            log.write_text(json.dumps(ds, ensure_ascii=False), encoding="utf-8")  # ghi trước khi chuyển
            shutil.move(str(p), str(dich))
            so += 1
        except OSError as e:
            print(f"Bỏ qua {p}: {e}")
    print(f"Đã chuyển {so} file. Kiểm tra xong thì tự xoá {CACH_LY} để lấy lại dung lượng.")


def lenh_undo(cac_goc):
    for goc in cac_goc:
        log = goc / LOG
        if not log.exists():
            print(f"{goc}: không có gì để hoàn tác.")
            continue
        con_lai, so = [], 0
        muc = json.loads(log.read_text(encoding="utf-8"))
        for i, (cu, moi) in enumerate(reversed(muc)):
            if TIEN_DO:  # không cho dừng giữa chừng khi đang trả file
                TIEN_DO("tra_file", moi, i, len(muc))
            if not Path(moi).exists():
                continue
            if Path(cu).exists():
                con_lai.append([cu, moi])
                print(f"Đã có file ở chỗ cũ, giữ nguyên: {moi}")
                continue
            Path(cu).parent.mkdir(parents=True, exist_ok=True)
            shutil.move(moi, cu)
            so += 1
        if con_lai:
            log.write_text(json.dumps(con_lai[::-1], ensure_ascii=False), encoding="utf-8")
        else:
            log.unlink()
        print(f"{goc}: đã trả lại {so} file.")


# ---------- 2. bản đồ dung lượng ----------
CHU_KY = [(b"\xff\xd8\xff", "jpg"), (b"\x89PNG\r\n\x1a\n", "png"), (b"GIF8", "gif"),
          (b"%PDF", "pdf"), (b"PK\x03\x04", "zip"), (b"Rar!\x1a\x07", "rar"),
          (b"7z\xbc\xaf\x27\x1c", "7z"), (b"\x1f\x8b\x08", "gz"), (b"\x1aE\xdf\xa3", "mkv"),
          (b"8BPS", "psd"), (b"MZ", "exe")]
HOP_LE = {"jpg": "jpg", "jpeg": "jpg", "png": "png", "gif": "gif", "pdf": "pdf",
          "zip": "zip", "docx": "zip", "xlsx": "zip", "pptx": "zip", "rar": "rar", "7z": "7z",
          "gz": "gz", "mkv": "mkv", "webm": "mkv", "psd": "psd", "exe": "exe", "dll": "exe",
          "webp": "webp", "wav": "wav", "avi": "avi", "mp4": "mp4", "mov": "mp4",
          "m4a": "mp4", "heic": "mp4"}


def loai_that(p):
    with open(p, "rb") as f:
        dau = f.read(16)
    if dau[:4] == b"RIFF":
        return {b"WEBP": "webp", b"WAVE": "wav", b"AVI ": "avi"}.get(dau[8:12])
    if dau[4:8] == b"ftyp":
        return "mp4"
    return next((loai for ky, loai in CHU_KY if dau.startswith(ky)), None)


def shortcut_hong(ds_lnk):
    if os.name != "nt" or not ds_lnk:
        return []
    with tempfile.NamedTemporaryFile("w", encoding="utf-8-sig", delete=False, suffix=".txt") as f:
        f.write("\n".join(ds_lnk))
    lenh = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8; $s=New-Object -ComObject WScript.Shell; "
            f"Get-Content -LiteralPath '{f.name.replace(chr(39), chr(39) * 2)}' -Encoding UTF8 | ForEach-Object {{ "
            "$t=$s.CreateShortcut($_).TargetPath; "
            "if($t -and -not (Test-Path -LiteralPath $t)){ \"$_  ->  $t\" } }")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", lenh], capture_output=True, timeout=600)
        return r.stdout.decode("utf-8", "replace").splitlines()
    finally:
        os.unlink(f.name)


def lenh_dia(goc, top):
    tong, to_nhat, cha, co_file = defaultdict(int), [], {}, set()
    lnk, hong, sai, loi, thu_tu = [], [], [], [], []
    tong_file, da = dem(goc), 0
    for d, con, files in duyet(goc, loi=loi):
        soi = nen_soi(d, goc)
        thu_tu.append(d)
        for e in con:
            cha[e.path] = d
        if files:
            co_file.add(d)
        for e in files:
            da += 1
            bao("quet", e.path, da, tong_file)
            try:
                if la_lien_ket(e):
                    if not os.path.exists(e.path):
                        hong.append(f"{e.path}  (liên kết hỏng)")
                    continue
                st = e.stat()
                tong[d] += st.st_size
                to_nhat.append((st.st_size, e.path))
                duoi = Path(e.name).suffix.lower().lstrip(".")
                if duoi == "lnk":
                    lnk.append(e.path)
                elif soi and duoi in HOP_LE and st.st_size and chi_tren_may(st):
                    that = loai_that(e.path)
                    if that and that != HOP_LE[duoi]:
                        sai.append(f"{e.path}  (đuôi .{duoi}, nội dung giống {that})")
            except OSError:
                loi.append(e.path)
    bao("loi_tat", goc)
    khong_rong = set(co_file) | set(loi)
    for d in reversed(thu_tu):  # cộng dồn từ dưới lên
        if d in cha:
            tong[cha[d]] += tong[d]
            if d in khong_rong:
                khong_rong.add(cha[d])
    cap1 = [(Path(d).name, tong[d]) for d in thu_tu if cha.get(d) == str(goc)]
    cap1.append(("", tong[str(goc)] - sum(n for _, n in cap1)))  # file nằm ngay ở gốc
    BAN_DO[:] = sorted((x for x in cap1 if x[1] > 0), key=lambda x: -x[1])[:30]
    rong = [d for d in thu_tu if d in cha and d not in khong_rong
            and (cha[d] in khong_rong or cha[d] == str(goc))
            and not {".git", CACH_LY} & set(Path(d).parts)]

    bc = [f"BÁO CÁO {goc}  —  tổng {cỡ(tong[str(goc)])}", "", "THƯ MỤC CẤP 1 VÀ 2 NẶNG NHẤT"]
    cap = [d for d in thu_tu if d != str(goc) and len(Path(d).relative_to(goc).parts) <= 2]
    lon_nhat = max((tong[d] for d in cap), default=0) or 1
    for d in sorted(cap, key=lambda d: -tong[d])[:top]:
        bc.append(f"  {cỡ(tong[d]):>10} {'#' * round(20 * tong[d] / lon_nhat):<20} {Path(d).relative_to(goc)}")
    bc += ["", "FILE NẶNG NHẤT"] + [f"  {cỡ(n):>10}  {p}" for n, p in sorted(to_nhat, reverse=True)[:top]]
    for ten, ds in (("SHORTCUT HỎNG", hong + shortcut_hong(lnk)), ("THƯ MỤC RỖNG", rong),
                    ("ĐUÔI KHÔNG KHỚP NỘI DUNG", sai)):
        bc += ["", f"{ten} ({len(ds)})"] + [f"  {x}" for x in ds]
    if loi:
        bc += ["", f"Không đọc được {len(loi)} mục (thiếu quyền), nên tổng có thể thấp hơn thực tế."]
    ra = Path.home() / "bao_cao_don_sau.txt"
    ra.write_text("\n".join(bc), encoding="utf-8")
    print("\n".join(bc[:2 * top + 8]))
    print(f"\nBáo cáo đầy đủ: {ra}")


# ---------- Thùng rác ----------
def co_thung_rac(p):
    """Chỉ ổ cứng gắn trong trên Windows; USB và ổ mạng thường không có Thùng rác."""
    if os.name != "nt" or str(p).startswith("\\\\"):
        return False
    import ctypes
    return ctypes.windll.kernel32.GetDriveTypeW(Path(p).anchor) == 3


def bo_vao_rac(p):
    """Trả về None nếu đã vào Thùng rác, ngược lại là lý do. Không bao giờ tự xoá hẳn."""
    if not co_thung_rac(p):
        return "ổ đĩa này không có Thùng rác"
    if len(str(p)) >= 259:
        return "đường dẫn quá dài"
    import ctypes
    from ctypes import wintypes

    class LENH(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", ctypes.c_void_p),
                    ("pTo", ctypes.c_void_p), ("fFlags", ctypes.c_uint16), ("huy", wintypes.BOOL),
                    ("anh_xa", ctypes.c_void_p), ("tieu_de", ctypes.c_void_p)]

    nguon = ctypes.create_unicode_buffer(str(p), len(str(p)) + 2)  # kết thúc bằng 2 ký tự rỗng
    # 0x4000: nếu Windows định xoá hẳn (quá lớn cho Thùng rác) thì phải hỏi người dùng
    lenh = LENH(None, 3, ctypes.addressof(nguon), None, 0x40 | 0x10 | 0x4 | 0x4000, False, None, None)
    ma = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(lenh))
    if ma or lenh.huy:
        return f"Windows không chuyển được (mã {ma})"
    return None


def lenh_bo_trung(cac_goc):
    """Đưa thư mục _file_trung vào Thùng rác."""
    ds = [g for g in cac_goc if (g / CACH_LY).is_dir()]
    if not ds:
        print("Không có thư mục _file_trung nào.")
        return
    for g in ds:
        print(f"  {g / CACH_LY}")
    if not hoi("Chuyển các thư mục _file_trung vào Thùng rác? (y/n): ", "y"):
        print("Chưa có gì thay đổi.")
        return
    for i, g in enumerate(ds):
        if TIEN_DO:
            TIEN_DO("xu_ly", str(g / CACH_LY), i, len(ds))
        loi = bo_vao_rac(g / CACH_LY)
        if loi:
            print(f"Không chuyển được {g / CACH_LY}: {loi}")
        else:
            (g / LOG).unlink(missing_ok=True)
            print(f"Đã chuyển vào Thùng rác: {g / CACH_LY}")


# ---------- 3. tàn dư dự án ----------
LUON_XOA = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".parcel-cache", ".turbo"}
CAN_DAU_HIEU = {"node_modules": ["package.json"], ".next": ["package.json"], ".nuxt": ["package.json"],
                "dist": ["package.json", "pyproject.toml", "setup.py"],
                "build": ["package.json", "pyproject.toml", "setup.py", "build.gradle"],
                "target": ["Cargo.toml", "pom.xml"]}
DAU_DU_AN = {x for ds in CAN_DAU_HIEU.values() for x in ds} | {".git"}
FILE_TAM = re.compile(r"(\.tmp|\.temp|\.log|\.dmp)$|^~\$", re.I)


def goc_nguy_hiem(g):
    nha = Path.home().resolve()
    cam = [os.environ.get(k) for k in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramData")]
    cam += [str(nha / "AppData")]
    return (g == Path(g.anchor) or g == nha or g in nha.parents
            or any(c and (g == Path(c) or Path(c) in g.parents) for c in cam))


def lan_sua_cuoi(du_an):
    """mtime mới nhất của mã nguồn, không tính thư mục sinh ra tự động."""
    moi = 0
    for _, _, files in duyet(du_an, BO_THU_MUC | LUON_XOA | set(CAN_DAU_HIEU)):
        for e in files:
            if not FILE_TAM.search(e.name):
                moi = max(moi, e.stat(follow_symlinks=False).st_mtime)
    return moi


def git_theo_doi(p):
    """True nếu thư mục có file đã commit (hoặc không kiểm tra được)."""
    if not any((d / ".git").exists() for d in p.parents):
        return False
    try:
        r = subprocess.run(["git", "-C", str(p.parent), "ls-files", "--", p.name],
                           capture_output=True, timeout=60)
        return r.returncode != 0 or bool(r.stdout.strip())
    except (OSError, subprocess.SubprocessError):
        return True


def lenh_rac(cac_goc, ngay, thung_rac=False):
    moc = time.time() - ngay * 86400
    tim, tuoi_du_an = {}, {}
    for goc in cac_goc:
        if goc_nguy_hiem(goc):
            print(f"Từ chối {goc}: quá rộng hoặc là thư mục hệ thống. Hãy chỉ thư mục dự án.")
            continue
        du_an_cua = {str(goc): None}
        tong_tm = dem(goc, BO_THU_MUC | LUON_XOA | set(CAN_DAU_HIEU), thu_muc=True)
        for i, (d, con, files) in enumerate(duyet(goc, {".git"})):
            bao("tim", d, i, tong_tm)
            THONG_KE.update(toi_uu=len(tim), byte=sum(tim.values()))
            co = {e.name for e in files} | {e.name for e in con}
            du_an = Path(d) if co & DAU_DU_AN else du_an_cua.get(d)
            for e in list(con):
                ten = e.name.lower()
                dung = ten in LUON_XOA or any((Path(d) / m).exists() for m in CAN_DAU_HIEU.get(ten, []))
                venv = (Path(e.path) / "pyvenv.cfg").exists()
                if dung or venv or ten == "node_modules":
                    con.remove(e)  # không đi vào trong
                    if not dung:
                        continue
                    da = du_an or Path(d)
                    if da not in tuoi_du_an:
                        tuoi_du_an[da] = lan_sua_cuoi(da)
                    if tuoi_du_an[da] < moc and not git_theo_doi(Path(e.path)):
                        tim[Path(e.path)] = sum(
                            f.stat(follow_symlinks=False).st_size
                            for _, _, fs in duyet(e.path) for f in fs)
                else:
                    du_an_cua[e.path] = du_an
            for e in files:
                if FILE_TAM.search(e.name) and not la_lien_ket(e):
                    st = e.stat()
                    if st.st_mtime < moc and not git_theo_doi(Path(e.path)):
                        tim[Path(e.path)] = st.st_size
    if thung_rac:
        for p in [p for p in tim if not co_thung_rac(p)]:
            print(f"Bỏ qua {p}: ổ đĩa này không có Thùng rác")
            del tim[p]
    if not tim:
        print(f"Không có gì cũ hơn {ngay} ngày để dọn.")
        return
    for p, n in sorted(tim.items(), key=lambda x: -x[1]):
        print(f"  {cỡ(n):>10}  {p}{os.sep if p.is_dir() else ''}")
    if thung_rac:
        print(f"\n{len(tim)} mục, {cỡ(sum(tim.values()))}.")
        if not hoi("Chuyển vào Thùng rác? (y/n): ", "y"):
            print("Chưa xoá gì.")
            return
        xong = 0
        for i, (p, n) in enumerate(tim.items()):
            if TIEN_DO:
                TIEN_DO("xu_ly", str(p), i, len(tim))
            loi = bo_vao_rac(p)
            if loi:
                print(f"Không chuyển được {p}: {loi}")
            else:
                xong += n
        print(f"Đã chuyển khoảng {cỡ(xong)} vào Thùng rác.")
        return
    print(f"\n{len(tim)} mục, {cỡ(sum(tim.values()))}. XOÁ HẲN, không vào Thùng rác, không hoàn tác được.")
    if not hoi("Gõ XOA để xác nhận: ", "xoa"):
        print("Chưa xoá gì.")
        return

    def go_chi_doc(ham, duong_dan, _):
        os.chmod(duong_dan, stat.S_IWRITE)
        ham(duong_dan)

    xoa, da_loi = 0, 0
    for i, (p, n) in enumerate(tim.items()):
        if TIEN_DO:
            TIEN_DO("xu_ly", str(p), i, len(tim))
        try:
            if p.is_dir():
                shutil.rmtree(p, onerror=go_chi_doc)
            else:
                p.unlink()
            xoa += n
        except OSError as e:
            da_loi += 1
            print(f"Không xoá được {p}: {e}")
    KET_QUA["giai_phong"] = xoa
    print(f"Đã giải phóng khoảng {cỡ(xoa)}" + (f", {da_loi} mục lỗi." if da_loi else "."))


def main():
    for luong in (sys.stdout, sys.stderr):
        luong.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("lenh", choices=["trung", "dia", "rac", "undo"])
    ap.add_argument("thu_muc", nargs="+", type=Path)
    ap.add_argument("--ngay", type=int, default=30, help="rac: chỉ dọn thứ cũ hơn N ngày (30)")
    ap.add_argument("--nguong", type=int, default=5, help="trung: độ lệch ảnh cho phép 0-16 (5)")
    ap.add_argument("--top", type=int, default=20, help="dia: số dòng mỗi bảng (20)")
    a = ap.parse_args()
    goc = [g.resolve() for g in a.thu_muc]
    for g in goc:
        if not g.is_dir():
            ap.error(f"không tìm thấy thư mục: {g}")
    if a.ngay < 0 or not 0 <= a.nguong <= 16:
        ap.error("--ngay phải >= 0, --nguong từ 0 đến 16")
    if a.lenh == "trung":
        lenh_trung(goc, a.nguong)
    elif a.lenh == "dia":
        lenh_dia(goc[0], a.top)
    elif a.lenh == "rac":
        lenh_rac(goc, a.ngay)
    else:
        lenh_undo(goc)


if __name__ == "__main__":
    main()
