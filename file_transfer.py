import os
import socket
from protocol import ACK, CHUNK, TIMEOUT_FILE, pack_file_header, pack_hi, read_frame

def unique_path(path):
    base, ext = os.path.splitext(path)
    n = 1
    while os.path.exists(path):
        path = f'{base} ({n}){ext}'
        n += 1
    return path

def send_file(node, peer, path):
    name = os.path.basename(path).replace('|', '_')
    sock = None
    try:
        size = os.path.getsize(path)
        sock = socket.create_connection((peer.ip, peer.tcp_port), timeout = 3)
        sock.settimeout(TIMEOUT_FILE)

        sock.sendall(pack_hi(node.name, node.tcp_port, 'file'))
        sock.sendall(pack_file_header(name, size))

        sent = 0
        last_pct = -1
        with open(path, 'rb') as f:
            while True:
                chunk = f.read(CHUNK)
                if not chunk:
                    break
                sock.sendall(chunk)
                sent += len(chunk)
                pct = 100 * sent // size if size else 100
                if pct != last_pct:
                    last_pct = pct
                    node.emit(
                        'file_progress',
                        name = peer.name,
                        filename = name,
                        percent = pct,
                        direction = 'send',
                    )

        sock.shutdown(socket.SHUT_WR)
        if sock.recv(1) != ACK:
            raise ConnectionError('bên nhận không xác nhận')
        
        node.emit('file_done', name = peer.name, filename = name, path = path, direction = 'send')
    except (OSError, ValueError) as e:
        node.emit('file_error', name = peer.name, filename = name, reason = str(e), direction = 'send')
    finally:
        if sock:
            try:
                sock.close()
            except OSError:
                pass

def receive_file(node, sock, sender):
    os.makedirs(node.downloads, exist_ok = True)
    part_path = None
    fname = ''
    try:
        sock.settimeout(TIMEOUT_FILE)
        frame = read_frame(sock)
        if frame[0] != 'FILE':
            raise ValueError('đang đợi gói FILE')
        
        _, raw_name, size = frame
        fname = os.path.basename(raw_name).replace('|', '_') or 'file'
        final_path = unique_path(os.path.join(node.downloads, fname))
        part_path = final_path + '.part'

        got = 0
        last_pct = -1
        with open(part_path, 'wb') as f:
            while got < size:
                chunk = sock.recv(min(CHUNK, size - got))
                if not chunk:
                    raise ConnectionError('mất kết nối giữa chừng')
                f.write(chunk)
                got += len(chunk)
                pct = 100 * got // size if size else 100
                if pct != last_pct:
                    last_pct = pct
                    node.emit(
                        'file_progress',
                        name = sender,
                        filename = fname,
                        percent = pct,
                        direction = 'recv',
                    )
        
        os.replace(part_path, final_path)
        sock.sendall(ACK)
        node.emit('file_done', name = sender, filename = fname, path = final_path, direction = 'recv')
    except (OSError, ValueError) as e:
        if part_path and os.path.exists(part_path):
            try:
                os.remove(part_path)
            except OSError:
                pass
        node.emit('file_error', name = sender, filename = fname, reason = str(e), direction = 'recv')
    finally:
        try:
            sock.close()
        except OSError:
            pass