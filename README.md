# 💬 LAN Chat \& File Sharing (Python Socket P2P)

Ứng dụng nhắn tin và truyền tệp tin ngang hàng (**Peer-to-Peer**) trong mạng nội bộ (**LAN**), được xây dựng hoàn toàn bằng **Python Standard Library** từ tầng giao vận (**Transport Layer – Raw TCP \& UDP Socket**) mà không sử dụng thư viện mạng bậc cao hay máy chủ trung tâm.

\---

## ✨ Tính năng nổi bật

* **Kiến trúc P2P không cần máy chủ trung tâm:** Mỗi máy vừa đóng vai trò lắng nghe kết nối TCP vừa chủ động kết nối ngang hàng tới các máy khác trong mạng LAN.
* **Khám phá Peer tự động qua UDP Broadcast:** Tự động phát hiện thiết bị mới tham gia mạng LAN, đồng bộ trạng thái `online` / `away` và tự động gỡ peer khi offline trên cổng UDP `9999`.
* **Nhắn tin đa luồng qua TCP:** Hỗ trợ chat song song nhiều cuộc trò chuyện độc lập, lưu lịch sử phiên chat, đếm số tin nhắn chưa đọc (`unread`) và tự động xử lý xung đột khi hai bên mở chat đồng thời.
* **Trạng thái đang soạn tin (`Typing Indicator`):** Hiển thị hiệu ứng động `● ○ ○` theo thời gian thực khi đối phương đang nhập tin nhắn, kèm cơ chế chống spam gói tin.
* **Truyền tệp tin nhị phân mọi định dạng:** Gửi/nhận ảnh, PDF, file nén (`.zip`, `.rar`)... qua kết nối TCP riêng biệt theo từng khối `64 KB` với thanh tiến độ thời gian thực, ghi qua tệp tạm `.part` an toàn, tự động đổi tên khi trùng file và xác nhận `ACK` từ bên nhận.
* **Giao diện Tkinter hiện đại \& an toàn đa luồng:**

  * Giao tiếp giữa các luồng mạng và luồng UI hoàn toàn qua hàng đợi `queue.Queue`.
  * Hỗ trợ **5 giao diện nền sáng** (*Hồng Phấn, Xanh Bầu Trời, Xanh Dương, Hồng Pastel, Cam Đào*) cùng chế độ **Dark Mode**.
  * Tùy chỉnh linh hoạt font chữ, cỡ chữ, ô nhập liệu tự giãn dòng (`Shift + Enter` xuống dòng, `Enter` gửi tin) và phím tắt `Ctrl + O` chọn file nhanh.

\---

## 🛠️ Công nghệ \& Yêu cầu hệ thống

* **Ngôn ngữ:** Python 3.8+
* **Thư viện sử dụng:** **100% thư viện chuẩn có sẵn của Python** (không cần cài đặt thêm gói qua `pip`):

  * `socket` – Lập trình mạng TCP (`SOCK\_STREAM`) và UDP (`SOCK\_DGRAM`)
  * `threading`, `queue` – Xử lý đa luồng và đồng bộ luồng giao diện
  * `tkinter` (`ttk`, `filedialog`, `messagebox`) – Giao diện người dùng đồ họa (GUI)
  * `os`, `sys`, `time`, `ctypes` – Quản lý tệp tin, thời gian và hiển thị sắc nét (DPI Awareness trên Windows)
* **Hệ điều hành:** Windows / Linux / macOS có hỗ trợ Tkinter.

\---

## 📂 Cấu trúc thư mục

```text
lan\_chat-socket/
├── main.py             # Điểm khởi chạy, cửa sổ đăng nhập, kiểm tra input và ghép các module
├── gui.py              # Giao diện Tkinter (ChatGUI), theme, typing indicator, xử lý lệnh \& sự kiện
├── discovery.py        # Module khám phá Peer và đồng bộ trạng thái online/away qua UDP Broadcast
├── chat\_node.py        # Module quản lý kết nối TCP đa luồng, nhắn tin, typing, lịch sử \& unread
├── file\_transfer.py    # Module gửi/nhận file nhị phân theo chunk 64 KB, file .part và xác nhận ACK
├── protocol.py         # Định nghĩa hằng số và hàm đóng gói/đọc gói tin giao thức (đã đóng băng)
├── PROTOCOL.md         # Tài liệu đặc tả chi tiết giao thức ứng dụng của nhóm
├── downloads/          # Thư mục mặc định lưu các tệp tin nhận được
├── tests/
│   └── fakes.py        # Backend giả lập (FakeDirectory) phục vụ kiểm thử cục bộ trên 1 máy
└── README.md           # Tài liệu giới thiệu và hướng dẫn sử dụng dự án
```

\---

## 🔌 Kiến trúc \& Giao thức tóm tắt

Ứng dụng tự thiết kế giao thức tầng ứng dụng dựa trên cơ chế phân tách trường bằng dấu `|` và độ dài payload cố định (chi tiết xem tại [`PROTOCOL.md`](PROTOCOL.md)):

|Thông số / Gói tin|Giá trị / Vai trò|
|-|-|
|**UDP Broadcast Port**|`9999` – Thông báo sự hiện diện, IP, cổng TCP và trạng thái (`online` / `away`)|
|**TCP Chat \& File**|Cổng do người dùng chọn (`1024–65535`, mặc định `5000`), phân tách luồng `chat` và `file`|
|**Giới hạn tên hiển thị**|`1–32 byte` UTF-8, không chứa ký tự `\|`|
|**Giới hạn tin nhắn (`MAX\_MSG`)**|`1 MB` (`1024 \* 1024` byte)|
|**Kích thước khối đọc/ghi (`CHUNK`)**|`64 KB` (`64 \* 1024` byte)|
|**Gói tin TCP chính**|`HI\|` (bắt tay định danh), `MSG\|` (tin nhắn), `TYPING\|` (đang nhập), `FILE\|` (header tệp), `BYE\|` (ngắt kết nối), `ACK` (`b'K'` xác nhận lưu file thành công)|

\---

## 🚀 Hướng dẫn cài đặt \& Chạy ứng dụng

### 1\. Tải mã nguồn về máy

```bash
git clone https://github.com/daokhanhbang27-dotcom/lan\_chat-socket.git
cd lan\_chat-socket
```

### 2\. Chạy chính thức trên 2 máy thật (cùng mạng LAN / Wi-Fi)

1. Kết nối cả 2 máy tính vào **cùng một mạng Wi-Fi hoặc Mobile Hotspot**.

> \*\*Lưu ý:\*\* Một số mạng Wi-Fi công cộng / trường học bật tính năng \*AP/Client Isolation\* sẽ chặn gói tin UDP Broadcast giữa các thiết bị. Khi chạy demo, ưu tiên dùng \*\*Hotspot phát từ điện thoại\*\* hoặc router nội bộ.

2. Trên cả 2 máy, mở Terminal tại thư mục `lan\_chat-socket` và chạy:

```bash
   python main.py
   ```

   *(Nếu Windows Defender Firewall hiện thông báo xin quyền truy cập mạng cho Python, hãy chọn **Allow** cho cả Private và Public networks.)*

3. Tại cửa sổ **LAN Chat - Đăng nhập**:

   * Nhập **Tên hiển thị** (khác nhau giữa các máy, tối đa 32 byte UTF-8, không chứa ký tự `|`).
   * Nhập **Cổng TCP** (mặc định `5000`).
   * Nhấn **Sẵn sàng rồi! Vào chat thôi!!!**
4. Chờ 1–2 giây để danh sách kết nối bên trái tự động hiện tên máy còn lại, sau đó **nhấp đúp vào tên** hoặc gõ `/chat <tên>` để bắt đầu trò chuyện và gửi file.

### 3\. Chạy kiểm thử cục bộ trên 1 máy (chế độ `--fake`)

Chế độ này sử dụng `FakeDirectory` kết hợp với `ChatNode` TCP thật để test chat, hiệu ứng `typing` và gửi file ngay trên cùng một máy tính:

```bash
# Cửa sổ Terminal 1 (ví dụ: tên Quan, cổng 5000)
python main.py --fake

# Cửa sổ Terminal 2 (ví dụ: tên Minh, cổng 6000)
python main.py --fake
```

> \*\*Lưu ý:\*\* Khi chạy 2 cửa sổ trên cùng một máy, cần nhập \*\*2 số cổng TCP khác nhau\*\* để tránh xung đột cổng.

\---

## ⌨️ Danh sách lệnh \& Phím tắt

Người dùng có thể thao tác trực tiếp bằng giao diện chuột hoặc sử dụng các lệnh trong khung nhập liệu:

|Lệnh / Thao tác|Mô tả chức năng|
|-|-|
|`/list`|Liệt kê danh sách các peer đang hoạt động trong mạng LAN kèm IP, cổng TCP và trạng thái|
|`/chat <tên\|số>`|Mở cuộc trò chuyện với peer theo tên hoặc số thứ tự (hoặc **nhấp đúp** vào tên ở cột trái)|
|`/send <đường dẫn>`|Gửi tệp tin tới người đang chat (hoặc bấm nút **Tải lên file** / phím tắt `Ctrl + O`)|
|`/leave`|Rời khỏi cuộc trò chuyện hiện tại và gửi tín hiệu `BYE\|` tới đối phương|
|`/status <online\|away>`|Chuyển đổi trạng thái hiển thị cá nhân (hoặc chọn ở góc dưới bên trái)|
|`/help`|Hiển thị danh sách nhanh các lệnh hỗ trợ|
|`/quit`|Gửi tín hiệu đóng kết nối an toàn và thoát chương trình|
|`Enter` / `Shift + Enter`|Gửi tin nhắn / Xuống dòng trong khung soạn thảo|

\---

## 🔍 Kiểm thử \& Phân tích gói tin (Wireshark)

### Bộ lọc Wireshark gợi ý khi bắt gói tin giữa 2 máy thật

Chọn giao diện mạng đang kết nối (ví dụ **Wi-Fi**) trên Wireshark và áp dụng các bộ lọc sau:

* **Bắt gói khám phá \& trạng thái UDP:**

```text
  udp.port == 9999
  ```

* **Bắt phiên chat \& truyền file TCP (giả sử dùng cổng `5000`):**

```text
  tcp.port == 5000
  ```

  *(Nhấp chuột phải vào một gói tin TCP → chọn **Follow → TCP Stream** để quan sát rõ chuỗi gói tin `HI|`, `MSG|`, `TYPING|`, `FILE|`, `BYE|`.)*

### Các kịch bản kiểm thử xử lý lỗi đã hỗ trợ

1. **Dữ liệu đăng nhập không hợp lệ:** Tên trống, chứa ký tự `|`, vượt quá 32 byte UTF-8 hoặc cổng nằm ngoài `1024–65535`.
2. **Xung đột cổng TCP:** Tự động cảnh báo và gợi ý tăng sang cổng kế tiếp nếu cổng đang bận.
3. **Thao tác khi chưa chọn đối tác:** Nhắn tin hoặc gửi file khi chưa mở `/chat` với ai.
4. **Đường dẫn tệp tin sai / không tồn tại:** Thông báo lỗi an toàn, không làm treo giao diện.
5. **Mất kết nối đột ngột:** Khi một bên tắt ứng dụng hoặc rớt mạng giữa chừng lúc đang chat/truyền file, hệ thống tự động dọn tệp tạm `.part`, đóng socket và báo lỗi mất kết nối.
6. **Xung đột mở chat đồng thời \& trùng tên file:** Tự động hội tụ về 1 kết nối duy nhất (`peer\_name < self.name`) và tự đánh số tệp trùng (`file (1).ext`, `file (2).ext`).

\---

## 👥 Phân công thành viên nhóm

|Vai trò|Phụ trách chính|Module đảm nhiệm|
|-|-|-|
|**Dương Hải My**|Khám phá Peer \& Đồng bộ trạng thái LAN (UDP Broadcast)|`discovery.py`|
|**Phạm Hồng Minh**|Kết nối ngang hàng, Nhắn tin \& Truyền tệp tin (TCP Multi-thread)|`chat\_node.py`, `file\_transfer.py`|
|**Đào Khánh Băng**|Thiết kế giao diện (GUI), Trải nghiệm người dùng \& Tích hợp hệ thống|`gui.py`, `main.py`, `tests/fakes.py`|
|**Cả nhóm**|Thiết kế, đóng băng giao thức \& Kiểm thử thực tế|`protocol.py`, `PROTOCOL.md`|

*(Cập nhật tên và MSSV các thành viên vào bảng trên trước khi nộp đồ án.)*

