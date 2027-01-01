# Broom

**Dọn máy tính gọn gàng, an toàn và dễ hiểu.**  
*Tidy your Windows computer safely and simply.*

🌐 **Ngôn ngữ / Language:** [Tiếng Việt](#tiếng-việt) | [English](#english)

📥 **[Tải về phiên bản mới nhất / Download Latest](https://github.com/tunghung10040-ux/broom/releases/latest)**

<!-- Kéo thả ảnh chụp giao diện vào đây khi sửa file trên GitHub -->
<img width="1109" height="811" alt="image" src="https://github.com/user-attachments/assets/4ab2a48e-7893-4f0c-833e-56f8eeb517f9" />

---

## Tiếng Việt

### Giới thiệu
Broom giúp bạn tìm file trùng, xem thứ gì đang chiếm ổ đĩa, dọn file thừa và quản lý app khởi động cùng máy. Dành cho Windows 10/11 (64-bit).

### Tính năng nổi bật
* **File trùng:** Tìm file y hệt, ảnh và video trông giống nhau. Bản thừa được dời riêng và lấy lại được.
* **Cái gì chiếm chỗ:** Biểu đồ dung lượng, file nặng, thư mục trống, lối tắt hỏng, file sai loại.
* **Dọn an toàn:** Chuyển vào Thùng rác, dọn file thừa của dự án lập trình, file Windows Update và WinSxS.
* **Khởi động cùng máy:** Giải thích dễ hiểu, bật hoặc tắt mà không gỡ app.
* **Gỡ app thừa và quyền riêng tư:** Xem trước, tạo điểm khôi phục, nhãn mức an toàn.
* **Zalo, Telegram:** Đo dung lượng đang chiếm, không tự xoá dữ liệu chat.
* **Giao diện và ngôn ngữ:** Sáng, Tối, Theo máy; Tiếng Việt và Tiếng Anh.

### Hướng dẫn sử dụng
1. **Cài đặt:** Giải nén `Broom-Setup-1.0.zip` và chạy `Broom-Setup-1.0.exe` (không cần quyền Admin). Nếu Windows SmartScreen cảnh báo, bấm **More info** -> **Run anyway**.
2. **Chọn chức năng** ở thanh bên trái.
3. **Chọn thư mục** cần kiểm tra rồi bấm nút màu xanh.
4. **Xem kỹ kết quả** trước khi đồng ý dời hoặc xoá.

### Lưu ý & Câu hỏi thường gặp
* **Quyền riêng tư:** File được xử lý trên máy bạn. App chỉ kết nối mạng để kiểm tra cập nhật qua GitHub và gửi phản hồi khi bạn bấm **Gửi** (gồm nội dung, thông tin liên hệ và ảnh bạn chọn).
* **Xoá hẳn thì không lấy lại được.** App đã gỡ phải cài lại từ Microsoft Store.
* **Trước khi gỡ app hoặc đổi thiết lập,** hãy đồng ý tạo điểm khôi phục.
* **So video giống nhau** cần cài thêm FFmpeg.
* **Máy cần có** Microsoft Edge WebView2 (thường có sẵn).

### 🛠️ Công cụ trực tuyến miễn phí khác
Khám phá thêm bộ công cụ tiện ích web hoàn toàn miễn phí tại **[Bokkie Tools](https://tools.bokkie.workers.dev/#/)** — hỗ trợ xử lý nhanh nhiều tác vụ trực tiếp trên trình duyệt mà không cần cài đặt.

## Chạy từ mã nguồn
```
pip install pywebview pillow
python broom_web.py
```
Đóng gói: `dong_goi.bat` → Inno Setup (`broom.iss`) → `python phat_hanh.py`

## Ghi công & Bản quyền 
Phát triển bởi **Bokkie**. [MIT License](LICENSE).

---

## English

### Overview
Broom finds duplicate files, shows what takes up disk space, clears leftovers and manages startup apps. For Windows 10/11 (64-bit).

### Key Features
* **Duplicates:** Finds identical files and look-alike photos and videos. Extra copies are moved aside and can be restored.
* **Disk usage:** Space map, large files, empty folders, broken shortcuts, wrong file types.
* **Safe cleanup:** Recycle Bin option, developer project leftovers, Windows Update files and WinSxS.
* **Startup apps:** Plain explanations; turn off without uninstalling.
* **Debloat and privacy:** Preview, restore point, safety labels.
* **Zalo, Telegram:** Shows how much space they use; never deletes chat data.
* **UI & Languages:** Light, Dark and System themes; Vietnamese and English.

### How to Use
1. **Install:** Extract `Broom-Setup-1.0.zip` and run `Broom-Setup-1.0.exe` (no Admin rights required). If Windows SmartScreen warns you, click **More info** -> **Run anyway**.
2. **Pick a tool** in the left sidebar.
3. **Choose a folder** and click the blue button.
4. **Review the results** before you agree to move or delete anything.

### Notes & FAQ
* **Privacy:** Files are processed on your device. The app only goes online to check GitHub for updates and to send feedback when you click **Send** (your text, contact details and chosen images).
* **Delete for good cannot be undone.** Removed apps must be reinstalled from Microsoft Store.
* **Before removing apps or changing settings,** accept the restore point.
* **Comparing similar videos** requires FFmpeg.
* **Requires** Microsoft Edge WebView2 (usually preinstalled).

---

## Run from source
```
pip install pywebview pillow
python broom_web.py
```
Build: `dong_goi.bat` → Inno Setup (`broom.iss`) → `python phat_hanh.py`

## Credits & License
Developed by **Bokkie**. [MIT License](LICENSE).

Font [Be Vietnam Pro](fonts/OFL.txt): SIL Open Font License. Built with pywebview and Pillow.
