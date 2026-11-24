# tests/test_contract.py - chạy từ thư mục gốc: python -m tests.test_contract
# Kiểm tra backend giả khớp backend thật về tên hàm và tên tham số, để đổi qua lại không vỡ GUI.
import inspect
import sys

from tests.fakes import FakeDirectory, FakeNode

# Hàm thật có mà bản giả được phép thiếu (tính năng tùy chọn chưa làm).
OPTIONAL = {'set_typing'}


def public(cls):
    return {
        name: list(inspect.signature(fn).parameters)[1:]          # bỏ self
        for name, fn in inspect.getmembers(cls, inspect.isfunction)
        if not name.startswith('_') or name == '__init__'
    }


def compare(fake, real):
    problems = []
    f, r = public(fake), public(real)
    for name, params in r.items():
        if name not in f:
            if name not in OPTIONAL:
                problems.append(f'{fake.__name__} thiếu hàm {name}({", ".join(params)})')
            continue
        missing = [p for p in params if p not in f[name]]
        if missing:
            problems.append(f'{fake.__name__}.{name} thiếu tham số {missing}')
        extra = [p for p in f[name] if p not in params]
        if extra and name != '__init__':
            problems.append(f'{fake.__name__}.{name} thừa tham số {extra}')
    return problems


def main():
    try:
        from discovery import PeerDirectory
        from chat_node import ChatNode
    except ImportError as e:
        print(f'Chưa có module thật ({e}), bỏ qua.')
        return 0
    problems = compare(FakeDirectory, PeerDirectory) + compare(FakeNode, ChatNode)
    for p in problems:
        print('KHÔNG KHỚP:', p)
    if not problems:
        print('Backend giả khớp backend thật.')
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
