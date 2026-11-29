# tests/fakes.py - backend giả để làm và thử GUI khi chưa có module thật.
import os
import threading
import time
from dataclasses import dataclass, replace
DELAYS = {
    'huy_online': 10,     #Huy đổi từ away sang online
    'minh_leaves': 25,    #Minh biến mất (offline)
    'huy_hello': 6,       #Huy nhắn tin lúc mình chưa mở chat với Huy
    'incoming_file': 14,  #Huy gửi file cho mình
}

@dataclass
class Peer:
    name: str
    ip: str
    tcp_port: int
    status: str
    last_seen: float


class _Timers:
    def __init__(self):
        self._timers = []

    def later(self, sec, fn, *args):
        t = threading.Timer(sec, fn, args)
        t.daemon = True
        t.start()
        self._timers.append(t)

    def cancel_all(self):
        for t in self._timers:
            t.cancel()
        self._timers.clear()


class FakeDirectory(_Timers):
    def __init__(self, name, tcp_port, emit, broadcast_addr='255.255.255.255', simulate=True):
        super().__init__()
        self.name, self.tcp_port, self.emit = name, tcp_port, emit
        self.simulate = simulate
        self.status = 'online'
        self._lock = threading.Lock()
        now = time.monotonic()
        self.peers = [
            Peer('Minh', '127.0.0.1', 6000, 'online', now),
            Peer('Huy', '127.0.0.1', 7000, 'away', now),
        ]

    def start(self):
        for p in self.get_peers():
            self.emit('peer_online', peer=p)
        if self.simulate:
            self.later(DELAYS['huy_online'], self._set_status, 'Huy', 'online')
            self.later(DELAYS['minh_leaves'], self._remove, 'Minh')

    def stop(self):
        self.cancel_all()

    def set_status(self, status):
        self.status = status

    def get_peers(self):
        with self._lock:
            return sorted((replace(p) for p in self.peers), key=lambda p: p.name.lower())

    def find(self, key):
        peers = self.get_peers()
        if key.isdigit() and 1 <= int(key) <= len(peers):
            return peers[int(key) - 1]
        return next((p for p in peers if p.name.lower() == key.lower()), None)

    def _set_status(self, name, status):
        with self._lock:
            p = next((p for p in self.peers if p.name == name), None)
            if p:
                p.status = status
                snap = replace(p)
        if p:
            self.emit('peer_status', peer=snap)

    def _remove(self, name):
        with self._lock:
            p = next((p for p in self.peers if p.name == name), None)
            if p:
                self.peers.remove(p)
        if p:
            self.emit('peer_offline', peer=p)


class FakeNode(_Timers):
    def __init__(self, name, tcp_port, directory, downloads='downloads', emit=print,
                 auto_open=True, simulate=True):
        super().__init__()
        self.name, self.tcp_port, self.directory = name, tcp_port, directory
        self.downloads, self.emit = downloads, emit
        self.auto_open, self.simulate = auto_open, simulate
        self._current = None
        self._history = {}   
        self._unread = {}
        self._lock = threading.Lock()

    def start(self):
        if self.simulate:
            self.later(DELAYS['huy_hello'], self._peer_says, 'Huy', 'Chào Quan, bạn có đó không?')
            self.later(DELAYS['incoming_file'], self._incoming_file, 'Huy', 'demo.txt')

    def open_chat(self, peer_name):
        peer = self.directory.find(peer_name)
        if peer is None:
            self.emit('error', text='Không tìm thấy peer này')
            return False
        with self._lock:
            self._current = peer.name
            history = list(self._history.get(peer.name, []))
            unread = self._unread.pop(peer.name, 0)
        self.emit('chat_opened', name=peer.name, history=history, unread=unread)
        return True

    def send_message(self, text):
        with self._lock:
            target = self._current
            if target:
                self._history.setdefault(target, []).append((self.name, text))
        if not target:
            self.emit('error', text='Chưa chọn ai để chat, dùng /chat')
            return
        if self.simulate:                   
            self.emit('typing', name=target, is_typing=True)
            self.later(0.8, self._peer_says, target, 'echo: ' + text)

    def send_typing(self, is_typing):
        pass                                
    def send_file(self, path):
        if not os.path.isfile(path):
            self.emit('error', text='file not found')
            return
        with self._lock:
            target = self._current
        if not target:
            self.emit('error', text='Chưa có đối tác để gửi file')
            return
        fname = os.path.basename(path)

        def run():
            for pct in range(0, 101, 10):
                if 'fail' in fname and pct == 50:       
                    self.emit('file_error', name=target, filename=fname,
                              reason='mất kết nối giữa chừng', direction='send')
                    return
                self.emit('file_progress', name=target, filename=fname,
                          percent=pct, direction='send')
                time.sleep(0.15)
            self.emit('file_done', name=target, filename=fname, path=path, direction='send')

        threading.Thread(target=run, daemon=True).start()

    def leave(self):
        with self._lock:
            name, self._current = self._current, None
        if name:
            self.emit('chat_closed', name=name, reason='leave')

    def unread_counts(self):
        with self._lock:
            return {n: c for n, c in self._unread.items() if c}

    def shutdown(self):
        self.cancel_all()

    # --- phần mô phỏng phía peer ---
    def _peer_says(self, name, text):
        with self._lock:
            self._history.setdefault(name, []).append((name, text))
            is_current = (self._current == name)
            idle = self._current is None
            if not is_current:
                self._unread[name] = self._unread.get(name, 0) + 1
            count = self._unread.get(name, 0)
        if is_current:
            self.emit('typing', name=name, is_typing=False)
            self.emit('message', name=name, text=text)
            return
        if idle and not self.auto_open:
            self.emit('chat_request', name=name)
        self.emit('unread', name=name, count=count)

    def _incoming_file(self, name, fname):
        for pct in range(0, 101, 20):
            self.emit('file_progress', name=name, filename=fname, percent=pct, direction='recv')
            time.sleep(0.2)
        self.emit('file_done', name=name, filename=fname,
                  path=os.path.join(self.downloads, fname), direction='recv')
