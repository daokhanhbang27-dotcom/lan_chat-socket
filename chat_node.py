import os
import socket
import threading

from file_transfer import receive_file, send_file as _send_file
from protocol import BYE, TIMEOUT_HI, pack_hi, pack_msg, pack_typing, read_frame


class Connection:
    def __init__(self, sock, name):
        self.sock = sock
        self.name = name
        self.send_lock = threading.Lock()
        self.history = []
        self.unread = 0
        self.quiet = False

class ChatNode:
    def __init__(self, name, tcp_port, directory, downloads='downloads', emit=print):
        self.name = name
        self.tcp_port = int(tcp_port)
        self.directory = directory
        self.downloads = downloads
        self.emit = emit
        self._conns = {}
        self._current = None
        self._lock = threading.Lock()
        self._closing = False

    def start(self):
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(('0.0.0.0', self.tcp_port))
        srv.listen()
        self._srv = srv
        threading.Thread(target=self._accept_loop, daemon=True).start()

    def _accept_loop(self):
        while not self._closing:
            try:
                sock, _addr = self._srv.accept()
            except OSError:
                break
            threading.Thread(
                target=self._handle_incoming, args=(sock,), daemon=True
            ).start()

    def _handle_incoming(self, sock):
        try:
            sock.settimeout(TIMEOUT_HI)
            frame = read_frame(sock)
            if frame[0] != 'HI':
                raise ValueError('Gói đầu tiên phải là HI')
            _, peer_name, _peer_port, kind = frame
            sock.settimeout(None)
        except (ValueError, OSError):
            sock.close()
            return

        if kind == 'file':
            receive_file(self, sock, peer_name)
        elif kind == 'chat':
            self._register(sock, peer_name)
        else:
            sock.close()

    def _register(self, sock, peer_name):
        opened_info = None
        with self._lock:
            old = self._conns.get(peer_name)
            if old:
                if peer_name < self.name:
                    old.quiet = True
                    self._close_sock(old.sock)
                else:
                    sock.close()
                    return

            conn = Connection(sock, peer_name)
            self._conns[peer_name] = conn
            if self._current is None:
                self._current = peer_name
                opened_info = (peer_name, list(conn.history), conn.unread)

        self.emit('info', text=f'{peer_name} vừa kết nối')
        if opened_info is not None:
            name, hist, unread = opened_info
            self.emit('chat_opened', name=name, history=hist, unread=unread)

        self._receive_loop(conn)

    @staticmethod
    def _close_sock(sock):
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            sock.close()
        except OSError:
            pass

    def open_chat(self, peer_or_name):
        if hasattr(peer_or_name, 'name'):
            peer_name = peer_or_name.name
            peer_obj = peer_or_name
        else:
            peer_name = peer_or_name
            peer_obj = None

        with self._lock:
            conn = self._conns.get(peer_name)

        if conn is None:
            peer = peer_obj or (
                self.directory.find(peer_name) if self.directory else None
            )
            if peer is None:
                self.emit('error', text=f'Không tìm thấy peer {peer_name}')
                return False
            try:
                sock = socket.create_connection((peer.ip, int(peer.tcp_port)), timeout=3)
                sock.settimeout(None)
                sock.sendall(pack_hi(self.name, self.tcp_port, 'chat'))
            except OSError as e:
                self.emit('error', text=f'Không kết nối được tới {peer_name}: {e}')
                return False

            conn = Connection(sock, peer.name)
            with self._lock:
                existing = self._conns.get(peer.name)
                if existing is not None and peer.name < self.name:
                    sock.close()
                    conn = existing
                else:
                    if existing is not None:
                        existing.quiet = True
                        self._close_sock(existing.sock)
                    self._conns[peer.name] = conn
                    threading.Thread(target=self._receive_loop, args=(conn,), daemon=True).start()
        self._switch_to(conn.name)
        return True

    def _switch_to(self, name):
        with self._lock:
            conn = self._conns.get(name)
            if conn is None:
                return
            self._current = name
            history = list(conn.history)
            unread = conn.unread
            conn.unread = 0
        self.emit('chat_opened', name=name, history=history, unread=unread)

    def _receive_loop(self, conn):
        reason = 'lost'
        try:
            while True:
                frame = read_frame(conn.sock)
                if frame[0] == 'MSG':
                    self._on_message(conn, frame[1])
                elif frame[0] == 'TYPING':
                    self.emit('typing', name=conn.name, is_typing=frame[1])
                elif frame[0] == 'BYE':
                    reason = 'bye'
                    break
        except (ValueError, OSError):
            pass
        finally:
            self._cleanup(conn, reason)

    def _on_message(self, conn, text):
        with self._lock:
            conn.history.append((conn.name, text))
            is_current = self._current == conn.name
            if not is_current:
                conn.unread += 1
            unread = conn.unread

        if is_current:
            self.emit('message', name=conn.name, text=text)
        else:
            self.emit('unread', name=conn.name, count=unread)

    def _cleanup(self, conn, reason):
        self._close_sock(conn.sock)
        if conn.quiet or self._closing:
            return

        removed = False
        with self._lock:
            if self._conns.get(conn.name) is conn:
                del self._conns[conn.name]
                removed = True
                if self._current == conn.name:
                    self._current = None

        if removed:
            self.emit('chat_closed', name=conn.name, reason=reason)

    def send_message(self, text):
        with self._lock:
            conn = self._conns.get(self._current)

        if conn is None:
            self.emit('error', text='Chưa chọn ai để chat, dùng /chat')
            return

        try:
            payload = pack_msg(text)
            with conn.send_lock:
                conn.sock.sendall(payload)
        except (OSError, ValueError) as e:
            if isinstance(e, ValueError):
                self.emit('error', text=str(e))
                return
            else:
                self._cleanup(conn, 'lost')
                return

        with self._lock:
            if self._conns.get(self._current) is conn:
                conn.history.append((self.name, text))

    def set_typing(self, is_typing):
        self.send_typing(is_typing)

    def send_typing(self, is_typing):
        with self._lock:
            conn = self._conns.get(self._current)
        if conn is None:
            return
        try:
            with conn.send_lock:
                conn.sock.sendall(pack_typing(bool(is_typing)))
        except OSError:
            pass

    def leave(self):
        with self._lock:
            conn = self._conns.pop(self._current, None)
            self._current = None

        if conn is None:
            return

        conn.quiet = True
        try:
            with conn.send_lock:
                conn.sock.sendall(BYE)
        except OSError:
            pass
        self._close_sock(conn.sock)
        self.emit('chat_closed', name=conn.name, reason='leave')

    def unread_counts(self):
        with self._lock:
            return {n: c.unread for n, c in self._conns.items() if c.unread > 0}

    def send_file(self, path):
        if not os.path.isfile(path):
            self.emit('error', text='file not found')
            return
        with self._lock:
            current_name = self._current
        peer = self.directory.find(current_name) if (current_name and self.directory) else None
        if peer is None:
            self.emit('error', text='Chưa chọn được người để gửi file')
            return
        threading.Thread(
            target=_send_file, args=(self, peer, path), daemon=True).start()

    def shutdown(self):
        self._closing = True
        with self._lock:
            conns = list(self._conns.values())
            self._conns.clear()
            self._current = None

        for c in conns:
            c.quiet = True
            try:
                with c.send_lock:
                    c.sock.sendall(BYE)
            except OSError:
                pass
            self._close_sock(c.sock)

        if hasattr(self, '_srv'):
            self._close_sock(self._srv)