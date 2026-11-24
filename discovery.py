import socket
import threading
import time
from dataclasses import dataclass, replace

from protocol import STATUSES, UDP_PORT, pack_hello, parse_hello


@dataclass
class Peer:
    name: str
    ip: str
    tcp_port: int
    status: str
    last_seen: float

def _ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('8.8.8.8', 80))
        return s.getsockname()[0]
    except OSError:
        try:
            return socket.gethostbyname(socket.gethostname())
        except OSError:
            return ''
    finally:
        s.close()
class PeerDirectory:
    INTERVAL = 3.0
    TIMEOUT = 10.0

    def __init__(self, name, tcp_port, emit, broadcast_addr='255.255.255.255'):
        pack_hello(name, tcp_port, 'online')
        self.name = name
        self.tcp_port = tcp_port
        self.emit = emit
        self.status = 'online'
        self._broadcast_addr = broadcast_addr
        self._targets = [broadcast_addr]
        self._peers = {}
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._rx = None
        self._tx = None

    def start(self):
        self._stop.clear()
        self._wake.clear()

        rx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        rx.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        if hasattr(socket, 'SO_REUSEPORT'):
            rx.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
        rx.bind(('', UDP_PORT))
        rx.settimeout(1.0)

        tx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        tx.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        ip = _ip()
        if ip and not ip.startswith('127.'):
            try:
                tx.bind((ip, 0))  # ép Windows gửi broadcast ra đúng card Wi-Fi/LAN
            except OSError:
                pass

        # Gửi cả 255.255.255.255 lẫn broadcast mạng con (vd 192.168.1.255)
        targets = {self._broadcast_addr}
        if self._broadcast_addr == '255.255.255.255' and ip and not ip.startswith('127.'):
            parts = ip.split('.')
            if len(parts) == 4:
                targets.add(f'{parts[0]}.{parts[1]}.{parts[2]}.255')
        self._targets = list(targets)
        self._rx, self._tx = rx, tx
        threading.Thread(target=self._listen_loop, daemon=True).start()
        threading.Thread(target=self._broadcast_loop, daemon=True).start()

    def stop(self):
        self._stop.set()
        self._wake.set()
        for s in (self._rx, self._tx):
            if s:
                try:
                    s.close()
                except OSError:
                    pass

    def set_status(self, status):
        if status not in STATUSES:
            raise ValueError(f'status không hợp lệ: {status}')
        with self._lock:
            self.status = status
        self._wake.set()

    def get_peers(self):
        with self._lock:
            return sorted(
                (replace(p) for p in self._peers.values()),
                key=lambda p: p.name.lower(),
            )

    def find(self, key):
        if not key:
            return None
        key = str(key).strip()
        peers = self.get_peers()
        if key.isdigit() and 1 <= int(key) <= len(peers):
            return peers[int(key) - 1]
        return next((p for p in peers if p.name.lower() == key.lower()), None)

    def _send_hello(self):
        with self._lock:
            status = self.status
        data = pack_hello(self.name, self.tcp_port, status)
        for addr in self._targets:
            try:
                self._tx.sendto(data, (addr, UDP_PORT))
            except OSError:
                pass

    def _broadcast_loop(self):
        while not self._stop.is_set():
            self._send_hello()
            self._wake.wait(self.INTERVAL)
            self._wake.clear()

    def _listen_loop(self):
        while not self._stop.is_set():
            try:
                data, addr = self._rx.recvfrom(1024)
            except socket.timeout:
                data = None
            except OSError:
                break
            if data:
                self._handle_hello(data, addr[0])
            self._prune()

    def _handle_hello(self, data, ip):
        try:
            name, port, status = parse_hello(data)
        except ValueError:
            return
        if (name, port) == (self.name, self.tcp_port):
            return

        now = time.monotonic()
        events = []
        with self._lock:
            key = (ip, port)
            p = self._peers.get(key)
            if p is None:
                p = self._peers[key] = Peer(name, ip, port, status, now)
                events.append(('peer_online', replace(p)))
            else:
                if p.status != status or p.name != name:
                    p.name = name
                    p.status = status
                    events.append(('peer_status', replace(p)))
                p.last_seen = now

        for ev, peer in events:
            self.emit(ev, peer=peer)

    def _prune(self):
        now = time.monotonic()
        gone = []
        with self._lock:
            for key, p in list(self._peers.items()):
                if now - p.last_seen > self.TIMEOUT:
                    gone.append(replace(self._peers.pop(key)))
        for peer in gone:
            self.emit('peer_offline', peer=peer)