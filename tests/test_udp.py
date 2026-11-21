import os
import socket
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from discovery import PeerDirectory
from protocol import UDP_PORT, pack_hello, parse_hello


def send_udp(data, ip='255.255.255.255'):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        if ip.endswith('.255'):
            s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        s.sendto(data, (ip, UDP_PORT))
    finally:
        s.close()


def test_auto():
    assert parse_hello(pack_hello('Quân', 5000, 'online')) == ('Quân', 5000, 'online')
    bad = [
        lambda: pack_hello('', 5000, 'online'),
        lambda: pack_hello('A|B', 5000, 'online'),
        lambda: pack_hello('a' * 33, 5000, 'online'),
        lambda: pack_hello('Quan', 5000, 'busy'),
        lambda: parse_hello(b'abc'),
        lambda: parse_hello(b'\xff\xfe'),
        lambda: parse_hello(b'HELLO|Quan|0|online'),
        lambda: parse_hello(b'HELLO|Quan|70000|online'),
        lambda: parse_hello(b'HELLO|Quan|5000|offline'),
    ]
    for fn in bad:
        try:
            fn()
            raise AssertionError('phải báo ValueError')
        except ValueError:
            pass
    print('[1/5] protocol HELLO: OK')

    events = []
    lock = threading.Lock()
    ref = [None]

    def on_event(ev, **kw):
        if ref[0]:
            ref[0].get_peers()
        with lock:
            events.append((ev, kw['peer']))

    a = PeerDirectory('Quan', 5001, on_event)
    b = PeerDirectory('Minh', 6001, lambda ev, **kw: None)
    ref[0] = a
    a.start()
    b.start()

    try:
        end = time.monotonic() + 4.5
        while time.monotonic() < end:
            if a.find('Minh') and b.find('Quan'):
                break
            time.sleep(0.1)

        assert a.find('Minh') and b.find('Quan'), '2 peer không thấy nhau'
        assert a.find('Quan') is None and b.find('Minh') is None, 'tự thấy chính mình'
        assert a.find('1') and a.find('minh')
        print('[2/5] peer_online & find: OK')

        t0 = time.monotonic()
        b.set_status('away')
        while time.monotonic() - t0 < 1.5:
            p = a.find('Minh')
            if p and p.status == 'away':
                break
            time.sleep(0.05)
        else:
            raise AssertionError('không nhận được away ngay')
        print(f'[3/5] peer_status (away sau {time.monotonic() - t0:.2f}s): OK')

        for junk in (b'abc', b'\xff\xfe', b'HELLO|Bad|99999|online', b'HELLO|A|B|5000|online'):
            send_udp(junk)
        send_udp(b'HELLO|Test|7777|online')
        time.sleep(0.5)
        assert a.find('Test') and a.find('Bad') is None
        print('[4/5] lọc gói rác & gói giả: OK')

        print('[5/5] đang chờ ~11s kiểm tra peer_offline...')
        b.stop()
        t0 = time.monotonic()
        while time.monotonic() - t0 < 13.0:
            with lock:
                if any(ev == 'peer_offline' and p.name == 'Minh' for ev, p in events):
                    break
            time.sleep(0.2)
        else:
            raise AssertionError('không thấy peer_offline sau 10s')
        assert a.find('Minh') is None
        print(f'[5/5] peer_offline (sau {time.monotonic() - t0:.2f}s): OK')
        print('PASS ALL')
    finally:
        a.stop()
        b.stop()


def run_cli(name, port, bcast='255.255.255.255'):
    def show(ev, **kw):
        p = kw['peer']
        print(f'\n[{time.strftime("%H:%M:%S")}] {ev}: {p.name} ({p.ip}:{p.tcp_port}) [{p.status}]')
        print('> ', end='', flush=True)

    d = PeerDirectory(name, port, show, broadcast_addr=bcast)
    d.start()
    print(f'UDP chạy: {name}:{port} -> {bcast}')
    print('Lệnh: online | away | list | find <key> | junk | fake <name> <port> | quit')

    try:
        while True:
            parts = input('> ').strip().split()
            if not parts:
                continue
            cmd = parts[0].lower()
            if cmd in ('online', 'away'):
                d.set_status(cmd)
            elif cmd == 'list':
                for i, p in enumerate(d.get_peers(), 1):
                    print(f'  {i}. {p.name}  {p.ip}:{p.tcp_port}  [{p.status}]')
            elif cmd == 'find' and len(parts) >= 2:
                print(d.find(parts[1]))
            elif cmd == 'junk':
                send_udp(b'abc', bcast)
            elif cmd == 'fake' and len(parts) >= 3:
                send_udp(f'HELLO|{parts[1]}|{parts[2]}|online'.encode(), bcast)
            elif cmd in ('quit', 'exit'):
                break
    except KeyboardInterrupt:
        print()
    finally:
        d.stop()


if __name__ == '__main__':
    if len(sys.argv) >= 2 and sys.argv[1] == '--auto':
        test_auto()
    elif len(sys.argv) >= 3:
        bcast = sys.argv[3] if len(sys.argv) >= 4 else '255.255.255.255'
        run_cli(sys.argv[1], int(sys.argv[2]), bcast)
    else:
        print('python tests/test_udp.py --auto')
        print('python tests/test_udp.py <name> <tcp_port> [broadcast_addr]')