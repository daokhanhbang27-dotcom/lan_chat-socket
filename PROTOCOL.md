# PROTOCOL.md

Đặc tả giao thức của đồ án LAN Chat & File Sharing. File này đi cùng `protocol.py`: hai file luôn phải khớp nhau. Sau khi nhóm chốt, cả hai đóng băng và gắn tag Git `protocol-v1`. Muốn sửa phải báo cả nhóm.

## 1. Tổng quan

Mỗi máy trong mạng LAN chạy cùng một chương trình, vừa là client vừa là server. Không có máy chủ trung tâm.

| Kênh | Giao thức | Cổng | Mục đích |
|---|---|---|---|
| Khám phá và trạng thái | UDP broadcast | 9999 | Thông báo peer đang online hoặc away |
| Chat và truyền file | TCP | Cổng riêng của mỗi máy, do người dùng chọn (gợi ý 5000) | Gửi tin nhắn và file |

## 2. Quy ước chung

**Bảng mã.** Header và nội dung văn bản dùng UTF-8.

**Độ dài tính theo byte.** Trường `length` của `MSG` là số byte UTF-8, không phải số ký tự. `Chào` có 4 ký tự nhưng 5 byte.

**Dấu phân cách.** Các trường header ngăn cách bằng `|`, trường cuối cũng kết thúc bằng `|` (trừ gói UDP HELLO). Mọi số viết dưới dạng chuỗi thập phân.

**Tên người dùng và tên file.**

- Không chứa `|`.
- Tên người dùng: 1–32 byte UTF-8. Tên file: tối đa 255 byte UTF-8.
- Bên gửi tự thay `|` trong tên file bằng `_`.
- Tên người dùng được kiểm tra ở **cả hai phía**: bên gửi từ chối đóng gói tên sai, bên nhận bỏ qua gói có tên sai (HELLO) hoặc đóng kết nối (HI). Nhờ vậy một máy gửi gói bậy cũng không làm hỏng danh sách peer của máy khác.

**Giới hạn và thời gian chờ.**

| Thông số | Giá trị | Khi vượt |
|---|---|---|
| Một trường header | 512 byte | Bên nhận đóng kết nối |
| Một tin nhắn | 1 MB (1 048 576 byte) | Bên nhận đóng kết nối, báo lỗi |
| Khối đọc/ghi dữ liệu | 64 KB | Không áp dụng |
| Cổng TCP | 1–65535 | Gói bị bỏ qua hoặc đóng kết nối |
| Chu kỳ HELLO | 3 giây | Không áp dụng |
| Peer offline | 10 giây không nghe HELLO | Xóa khỏi danh sách |
| Chờ gói `HI` đầu tiên | 5 giây | Đóng kết nối |
| Chờ dữ liệu trên kênh file | 30 giây | Báo lỗi file |

## 3. Kênh UDP: HELLO

### 3.1. Định dạng

```
HELLO|<name>|<tcp_port>|<status>
```

| Trường | Giá trị hợp lệ |
|---|---|
| `name` | 1–32 byte, không chứa `|` |
| `tcp_port` | 1–65535 |
| `status` | `online` hoặc `away` |

Ví dụ: `HELLO|Quan|5000|online`

### 3.2. Gửi và nhận

- Gửi tới `255.255.255.255:9999`, bật `SO_BROADCAST`, mỗi 3 giây.
- Khi đổi trạng thái, gửi ngay một gói mới, không chờ chu kỳ.
- IP của peer lấy từ địa chỉ nguồn của datagram (`recvfrom`), không lấy từ nội dung gói.
- Bên nhận bỏ qua gói khi: không đủ 4 trường, `status` sai, tên không hợp lệ, cổng ngoài 1–65535, hoặc gói do chính mình gửi (cùng `name` và `tcp_port`).

### 3.3. Định danh và offline

- Peer được định danh bằng `(ip, tcp_port)`, không dùng `name`: hai máy có thể trùng tên, và nhiều bản chạy trên một máy thì chỉ khác cổng.
- Quá 10 giây không nghe HELLO từ một peer thì xóa peer đó và phát sự kiện `peer_offline`. Không có gói báo offline riêng.
- Tính thời gian bằng `time.monotonic()`, không dùng `time.time()`.

## 4. Kênh TCP: quy tắc chung

### 4.1. Gói đầu tiên của mọi kết nối là HI

```
HI|<name>|<tcp_port>|<kind>|
```

| Trường | Giá trị |
|---|---|
| `name` | Tên người gọi, theo quy tắc mục 2 |
| `tcp_port` | Cổng TCP mà người gọi đang nghe |
| `kind` | `chat` hoặc `file` |

Khi `accept()`, bên nhận chỉ thấy IP và cổng tạm của bên gọi, không biết đó là ai. `HI` cho biết điều đó, còn `kind` cho biết kết nối này là kênh chat (giữ lại trong bảng kết nối) hay kênh file (nhận file rồi đóng).

Gói đầu không phải `HI`, tên sai, cổng sai hoặc `kind` sai thì bên nhận đóng kết nối đó và các kết nối khác vẫn chạy bình thường.

### 4.2. Đọc dữ liệu

TCP là dòng byte, một lần `recv()` có thể nhận nửa gói hoặc nhiều gói dính nhau. Bên nhận phải:

- Đọc header từng trường theo dấu `|`.
- Với phần nội dung có độ dài khai báo (`MSG`, `FILE`), lặp `recv()` cho đến khi đủ đúng số byte.
- Coi `recv()` trả về `b''` là peer đã đóng kết nối, không phải gói rỗng.

### 4.3. Gửi dữ liệu

Dùng `sendall()`. Mỗi socket chat có một lock gửi riêng để hai luồng không gửi xen kẽ làm hỏng khung.

## 5. Tin nhắn: MSG

```
MSG|<byte_length>|<nội dung UTF-8>
```

Ví dụ, `Chào Minh, sẵn sàng demo chưa?` có 30 ký tự, 35 byte:

```
MSG|35|Chào Minh, sẵn sàng demo chưa?
```

- Nội dung có thể chứa `|` vì bên nhận đọc theo độ dài.
- `byte_length` từ 0 đến 1 048 576.
- Giao diện không gửi tin rỗng.

## 6. Truyền file: FILE

### 6.1. Nguyên tắc

Mỗi lần gửi file mở một kết nối TCP riêng, tách khỏi kết nối chat. Chat vẫn chạy trong lúc file đang truyền, và một file lỗi không làm hỏng khung chat.

### 6.2. Định dạng

Sau `HI` với `kind=file`:

```
FILE|<filename>|<filesize>|
<filesize byte nhị phân>
```

`filename` là tên file gốc, không có đường dẫn. `filesize` là số nguyên không âm. Phần nội dung là dữ liệu thô, không mã hóa và không thêm ký tự xuống dòng.

### 6.3. Luồng gửi

1. Mở kết nối TCP tới peer, timeout kết nối 3 giây.
2. Gửi `HI|<name>|<tcp_port>|file|`, rồi header `FILE|...`.
3. Đọc file theo khối 64 KB và `sendall()`. Cập nhật tiến độ khi phần trăm đổi.
4. Gọi `shutdown(SHUT_WR)` để báo đã gửi hết.
5. Chờ byte `K` (tối đa 30 giây). Có `K`: thành công. Không có: báo lỗi.
6. Đóng socket.

### 6.4. Luồng nhận

1. Nhận `HI` (`kind=file`) và header `FILE`. Lấy phần tên cuối của `filename` để chặn kiểu `../../x`.
2. Tạo `downloads/<filename>.part`. Nếu tên đã tồn tại, thêm `(1)`, `(2)`... trước phần mở rộng.
3. Đọc đúng `filesize` byte vào file `.part`, cập nhật tiến độ.
4. Đủ byte: đổi `.part` thành tên thật, gửi `K`, phát sự kiện thành công, đóng socket.
5. Lỗi giữa chừng (peer đóng sớm, hết 30 giây, lỗi ghi): xóa `.part`, phát sự kiện lỗi, đóng socket.

### 6.5. Byte `K`

`K` xác nhận bên nhận đã lưu xong file. Không có nó, bên gửi chỉ biết dữ liệu đã vào bộ đệm hệ điều hành, chưa chắc bên kia đã nhận đủ.

## 7. Kết thúc kết nối: BYE

```
BYE|
```

- Gửi khi `/leave` hoặc thoát chương trình, trước khi đóng socket. Bên nhận kết thúc chat bình thường với lý do `bye`.
- Nếu `recv()` trả `b''` hoặc ném `OSError` mà không có `BYE`, coi là mất kết nối đột ngột (lý do `lost`) và xóa kết nối đó.
- Mỗi cặp peer chỉ giữ một kết nối chat. Khi hai bên `/chat` nhau gần như cùng lúc, giữ kết nối do bên có tên nhỏ hơn (so sánh chuỗi) mở, đóng kết nối còn lại.

## 8. Tùy chọn: báo đang soạn tin (TYPING)

Gói này đã có trong `protocol.py` ngay từ đầu để không phải sửa file sau khi đóng băng. Tính năng chỉ được làm ở `ChatNode` và giao diện nếu cả nhóm xong phần lõi trước Code Freeze (26/11). Chưa làm thì `ChatNode` bỏ qua gói này, kết nối không bị ảnh hưởng.

```
TYPING|<0 hoặc 1>|
```

`1` là đang soạn, `0` là dừng. Chỉ gửi trên kết nối chat, tới đối tác hiện tại.

**Bên gửi.**

- Gửi `TYPING|1|` khi người dùng bắt đầu gõ, sau đó gửi lại tối đa mỗi 2 giây khi còn gõ.
- Gửi `TYPING|0|` khi gửi tin, khi xóa hết ô nhập, hoặc sau 3 giây không gõ thêm.

**Bên nhận.**

- Phát sự kiện `typing(name, is_typing)`.
- Giao diện chỉ hiện dòng `"Minh đang soạn tin..."` khi `name` là đối tác hiện tại.
- Ẩn dòng này khi nhận `is_typing=False`, khi nhận tin nhắn từ `name`, hoặc sau 5 giây không nhận gói mới (phòng khi gói `0` bị mất do đứt kết nối).

## 9. Sự kiện giao diện bổ sung

Các sự kiện khác nằm ở mục 3 của tài liệu hướng dẫn kỹ thuật. Hai sự kiện dưới đây là phần bổ sung.

| Sự kiện | Dữ liệu | Khi nào | Giao diện làm gì |
|---|---|---|---|
| `chat_request` | `name` | Có kết nối chat đến lúc không có đối tác hiện tại, và `ChatNode` chạy với `auto_open=False` | In `"Quan muốn chat với bạn, gõ /chat Quan để trả lời"` |
| `typing` | `name`, `is_typing` | Nhận gói `TYPING` (mục 8) | Hiện hoặc ẩn dòng `"Minh đang soạn tin..."` |

**`chat_request` không đổi giao thức mạng.** Nó chỉ quyết định `ChatNode` có tự đặt người gọi làm đối tác hay không:

- `auto_open=True` (mặc định, theo gợi ý của đề): người gọi trở thành đối tác hiện tại ngay.
- `auto_open=False`: kết nối vẫn được giữ và đăng ký, nhưng `ChatNode` không đổi đối tác mà phát `chat_request`. Tin đến trước khi người dùng gõ `/chat Quan` được tính là chưa đọc.

Nhóm chọn giá trị mặc định khi họp.

## 10. Các trường hợp lỗi

| Tình huống | Bên phát hiện | Xử lý |
|---|---|---|
| Gói UDP sai định dạng hoặc tên sai | Bên nhận UDP | Bỏ qua |
| Gói TCP đầu không phải `HI`, tên sai, cổng sai hoặc `kind` sai | Bên nhận TCP | Đóng kết nối |
| `MSG` vượt 1 MB | Bên nhận | Đóng kết nối, báo lỗi |
| Header vượt 512 byte | Bên nhận | Đóng kết nối, báo lỗi |
| `FILE` có `filesize` âm | Bên nhận | Đóng kết nối |
| Gói `TYPING` sai giá trị | Bên nhận | Đóng kết nối |
| Peer đóng khi đang truyền file | Cả hai bên | Xóa `.part`, báo lỗi |
| Không nhận được `K` trong 30 giây | Bên gửi | Báo lỗi file |
| Peer crash giữa chat | Bên còn lại | Xóa kết nối, báo mất kết nối |

Không lỗi nào được làm crash cả chương trình: mọi ngoại lệ mạng đều bị bắt ở tầng module.

## 11. Ví dụ luồng hoàn chỉnh

Ba máy: Quan (192.168.1.10, TCP 5000), Minh (192.168.1.12, TCP 6000), Huy (192.168.1.20, TCP 5000).

**Khám phá (UDP):**

```
Quan -> broadcast:9999   HELLO|Quan|5000|online     (mỗi 3 giây)
Minh -> broadcast:9999   HELLO|Minh|6000|online
Minh -> broadcast:9999   HELLO|Minh|6000|away       (gửi ngay khi đổi trạng thái)
```

**Chat (TCP, một kết nối dùng hai chiều):**

```
Quan -> Minh:6000   HI|Quan|5000|chat|
Quan -> Minh:6000   TYPING|1|                        (tùy chọn)
Quan -> Minh:6000   MSG|35|Chào Minh, sẵn sàng demo chưa?
Minh -> Quan        MSG|29|Rồi! Gửi mình slide nhé
Quan -> Minh:6000   BYE|
```

**Gửi file (kết nối riêng):**

```
Quan -> Minh:6000   HI|Quan|5000|file|
Quan -> Minh:6000   FILE|slides.pdf|2516582|<2 516 582 byte nhị phân>
Minh -> Quan        K
```

## 12. Kiểm thử đặc tả

Mỗi bài dưới đây phải pass trước khi đóng băng:

1. `pack_hello` rồi `parse_hello` trả về đúng dữ liệu ban đầu.
2. Tên rỗng, chứa `|` hoặc dài hơn 32 byte bị từ chối ở `pack_hello` và `pack_hi`.
3. Cùng tên sai đó, `parse_hello` ném `ValueError` và `read_frame` từ chối gói `HI`.
4. `pack_msg` với tiếng Việt có độ dài byte đúng, `read_frame` đọc lại đúng, kể cả khi nội dung chứa `|`.
5. Gói `MSG` bị xẻ thành nhiều đoạn (gửi qua `nc` với `sleep`) vẫn đọc đủ.
6. Nhiều gói dính trong một lần `sendall` được tách đúng.
7. `FILE` có `filesize = 0` nhận được file rỗng và trả `K`.
8. Tên file chứa `|` được thay bằng `_`.
9. Peer đóng giữa lúc nhận `FILE` thì `.part` bị xóa.
10. `HI` có `kind` hoặc cổng sai thì kết nối bị đóng, chương trình vẫn chạy.
11. `TYPING|1|` và `TYPING|0|` đọc đúng, `TYPING|2|` bị từ chối.
12. `recv()` trả `b''` không gây vòng lặp vô hạn (`read_frame` ném `ConnectionError`).

## 13. Lịch sử thay đổi

| Phiên bản | Ngày | Nội dung |
|---|---|---|
| v1 (nháp) | 13/11/2026 | Bản đầu |
| v1.1 | 16/11/2026 | Kiểm tra tên khi nhận (`HI` và `HELLO`); thêm gói `TYPING` tùy chọn; ghi nhận sự kiện `chat_request` và `typing` |

Khi nhóm chốt, đổi trạng thái thành `v1.1 - đã duyệt` và gắn tag Git `protocol-v1` cho cả `PROTOCOL.md` lẫn `protocol.py`.
