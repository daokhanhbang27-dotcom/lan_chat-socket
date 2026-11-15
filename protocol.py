# protocol.py - đóng băng sau buổi họp chốt. Muốn sửa phải báo cả nhóm.
UDP_PORT = 9999
ENC = 'utf-8'
CHUNK = 64 * 1024          # kích thước khối đọc/ghi khi truyền dữ liệu lớn
MAX_MSG = 1024 * 1024      # 1 MB, giới hạn nội dung một tin nhắn
MAX_HEADER = 512           # giới hạn một trường header
MAX_NAME = 32              # độ dài tối đa tên người dùng (byte)
MAX_FILENAME = 255         # độ dài tối đa tên file (byte)
TIMEOUT_HI = 5             # giây chờ gói HI đầu tiên
TIMEOUT_FILE = 30          # giây chờ dữ liệu file trước khi báo lỗi
BYE = b'BYE|'
ACK = b'K'                 # bên nhận xác nhận đã lưu file xong

STATUSES = ('online', 'away')
KINDS = ('chat', 'file')


def recv_exact(sock, n):
    '''Đọc đúng n byte. Peer đóng giữa chừng thì ném ConnectionError.'''
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(min(CHUNK, n - len(buf)))
        if not chunk:
            raise ConnectionError('peer đã đóng kết nối')
        buf += chunk
    return bytes(buf)


def recv_field(sock):
    '''Đọc từng byte tới dấu | và trả về phần đứng trước nó.'''
    out = bytearray()
    while True:
        b = sock.recv(1)
        if not b:
            raise ConnectionError('peer đã đóng kết nối')
        if b == b'|':
            return out.decode(ENC)
        out += b
        if len(out) > MAX_HEADER:
            raise ValueError('header quá dài')


def _parse_port(text):
    port = int(text)
    if not 1 <= port <= 65535:
        raise ValueError('cổng không hợp lệ')
    return port


def read_frame(sock):
    '''Đọc một gói TCP. Trả về tuple; gói rác thì ném ValueError.'''
    t = recv_field(sock)
    if t == 'HI':
        name = recv_field(sock)
        _check_name(name)
        port = _parse_port(recv_field(sock))
        kind = recv_field(sock)
        if kind not in KINDS:
            raise ValueError('kind không hợp lệ')
        return ('HI', name, port, kind)
    if t == 'MSG':
        n = int(recv_field(sock))
        if not 0 <= n <= MAX_MSG:
            raise ValueError('độ dài tin không hợp lệ')
        return ('MSG', recv_exact(sock, n).decode(ENC))
    if t == 'FILE':
        name = recv_field(sock)
        size = int(recv_field(sock))
        if size < 0:
            raise ValueError('kích thước file âm')
        return ('FILE', name, size)   # bên gọi tự đọc đúng size byte tiếp theo
    if t == 'TYPING':
        flag = recv_field(sock)
        if flag not in ('0', '1'):
            raise ValueError('TYPING sai định dạng')
        return ('TYPING', flag == '1')
    if t == 'BYE':
        return ('BYE',)
    raise ValueError(f'gói lạ: {t!r}')


def pack_hi(name, port, kind):
    _check_name(name)
    if kind not in KINDS:
        raise ValueError('kind không hợp lệ')
    return f'HI|{name}|{port}|{kind}|'.encode(ENC)


def pack_msg(text):
    data = text.encode(ENC)
    if len(data) > MAX_MSG:
        raise ValueError('tin nhắn quá dài')
    return b'MSG|%d|' % len(data) + data   # độ dài tính trên BYTE


def pack_file_header(filename, size):
    filename = filename.replace('|', '_')
    if len(filename.encode(ENC)) > MAX_FILENAME:
        raise ValueError('tên file quá dài')
    return f'FILE|{filename}|{size}|'.encode(ENC)


def pack_typing(is_typing):
    return b'TYPING|1|' if is_typing else b'TYPING|0|'


def pack_hello(name, port, status):
    _check_name(name)
    if status not in STATUSES:
        raise ValueError('status không hợp lệ')
    return f'HELLO|{name}|{port}|{status}'.encode(ENC)


def parse_hello(data):
    p = data.decode(ENC).split('|')
    if len(p) != 4 or p[0] != 'HELLO' or p[3] not in STATUSES:
        raise ValueError('HELLO sai định dạng')
    _check_name(p[1])
    return p[1], _parse_port(p[2]), p[3]


def _check_name(name):
    if not name or '|' in name or len(name.encode(ENC)) > MAX_NAME:
        raise ValueError('tên không hợp lệ')
