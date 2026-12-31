"""Chạy sau khi Inno Setup tạo xong bộ cài: nén thành zip, tính sha256, ghi version.json."""
import hashlib
import json
import re
import zipfile
from pathlib import Path

import cap_nhat

goc = Path(__file__).resolve().parent
ban = cap_nhat.PHIEN_BAN
cai = goc / "dist" / f"Broom-Setup-{ban}.exe"
if not cai.is_file():
    raise SystemExit(f"Chưa thấy {cai}. Hãy tạo bộ cài bằng Inno Setup trước.")
goi = cai.with_suffix(".zip")
with zipfile.ZipFile(goi, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(cai, cai.name)
ma = hashlib.sha256(goi.read_bytes()).hexdigest()
tep = goc / "version.json"
cu = json.loads(tep.read_text(encoding="utf-8")) if tep.is_file() else {}
url = cap_nhat.URL_PHIEN_BAN
tim = re.search(r"github(?:usercontent)?\.com/([\w.-]+)/([\w.-]+)", url)
if not tim or "TEN_TAI_KHOAN" in url:
    raise SystemExit(f"URL_PHIEN_BAN trong cap_nhat.py chưa đúng: {url}\n"
                     "Dạng đúng: https://raw.githubusercontent.com/<tài khoản>/<kho>/main/version.json")
kho = f"{tim[1]}/{tim[2].removesuffix('.git')}"
dung = f"https://raw.githubusercontent.com/{kho}/main/version.json"
if not url.startswith("https://raw.githubusercontent.com/"):
    print(f'LƯU Ý: app sẽ không kiểm tra được cập nhật. Sửa dòng trong cap_nhat.py thành:\nURL_PHIEN_BAN = "{dung}"\n')
tep.write_text(json.dumps({
    "version": ban,
    "is_critical": cu.get("is_critical", False),
    "download_url": f"https://github.com/{kho}/releases/download/v{ban}/{goi.name}",
    "sha256": ma,
}, indent=2), encoding="utf-8")
print(f"Đã tạo {goi.name}\nsha256: {ma}\nĐã cập nhật version.json (is_critical giữ nguyên).")
