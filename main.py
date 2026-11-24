# main.py
import queue
import socket
import sys
import threading
import tkinter as tk
from tkinter import messagebox
from protocol import MAX_NAME, ENC
if '--fake' in sys.argv: # python main.py --fake: chạy với backend giả
    from tests.fakes import FakeDirectory as PeerDirectory
    from tests.fakes import FakeNode as ChatNode
else:
    from discovery import PeerDirectory
    from chat_node import ChatNode
from gui import ChatGUI
def getip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('8.8.8.8', 80))
        return s.getsockname()[0]
    except OSError:
        try:
            return socket.gethostbyname(socket.gethostname())
        except OSError:
            return '127.0.0.1'
    finally:
        s.close()
class LoginWindow:
    def __init__(self, root, ip, on_submit):
        self.root = root
        self.on_submit = on_submit
        self.result = None

        self.win = tk.Toplevel(root)
        self.win.title('LAN Chat - Đăng nhập')
        self.win.resizable(False, False)
        self.win.configure(bg='#FEE5E1')
        self.win.protocol('WM_DELETE_WINDOW', self._on_cancel)

        #Đầu trang cho đẹp
        banner = tk.Frame(self.win, bg='#6A9CFD', pady=16, padx=20)
        banner.pack(fill='x')
        tk.Label(
            banner, text='💬WELCOME TO NEW CHATTING',
            bg='#6A9CFD', fg='#FFFFFF', font=('Segoe UI', 14, 'bold'),
        ).pack(anchor='w')
        tk.Label(
            banner, text=f'IP máy của bạn: {ip}',
            bg='#6A9CFD', fg='#E8F1FF', font=('Segoe UI', 9),
        ).pack(anchor='w', pady=(2, 0))
        #Khung nhập
        body = tk.Frame(self.win, bg='#FEE5E1', padx=24, pady=16)
        body.pack(fill='both', expand=True)
        tk.Label(
            body, text='Tên hiển thị (1–32 byte, không chứa |):',
            bg='#FEE5E1', fg='#38211E', font=('Segoe UI', 9, 'bold'),
        ).pack(anchor='w')
        self.name_var = tk.StringVar()
        self.name_entry = tk.Entry(
            body, textvariable=self.name_var, font=('Segoe UI', 10),
            relief='flat', bg='#FFFFFF', fg='#1F2937',
            highlightthickness=1, highlightbackground='#FFBFB3', highlightcolor='#6A9CFD',
        )
        self.name_entry.pack(fill='x', ipady=5, pady=(4, 12))
        tk.Label(
            body, text='Cổng TCP (1024–65535):',
            bg='#FEE5E1', fg='#38211E', font=('Segoe UI', 9, 'bold'),
        ).pack(anchor='w')
        self.port_var = tk.StringVar(value='5000')
        self.port_entry = tk.Entry(
            body, textvariable=self.port_var, font=('Segoe UI', 10),
            relief='flat', bg='#FFFFFF', fg='#1F2937',
            highlightthickness=1, highlightbackground='#FFBFB3', highlightcolor='#6A9CFD',
        )
        self.port_entry.pack(fill='x', ipady=5, pady=(4, 8))
        self.err_lbl = tk.Label(
            body, text='', bg='#FEE5E1', fg='#C81E1E',
            font=('Segoe UI', 9, 'bold'), wraplength=340, justify='left',
        )
        self.err_lbl.pack(fill='x', pady=(0, 8))
        btn_join = tk.Button(
            body, text='Sẵn sàng rồi! Vào chat thôi!!!', command=self._try_submit,
            bg='#6A9CFD', fg='#FFFFFF', activebackground='#4F86F7',
            activeforeground='#FFFFFF', relief='flat',
            font=('Segoe UI', 10, 'bold'), pady=8, cursor='hand2',
        )
        btn_join.pack(fill='x')
        self.name_entry.bind('<Return>', lambda e: self.port_entry.focus_set())
        self.port_entry.bind('<Return>', lambda e: self._try_submit())
        #Lấy kích thước theo nội dung 
        self.win.update_idletasks()
        w = max(400, self.win.winfo_reqwidth())
        h = self.win.winfo_reqheight()
        x = (self.win.winfo_screenwidth() - w) // 2
        y = (self.win.winfo_screenheight() - h) // 2
        self.win.geometry(f'{w}x{h}+{x}+{y}')
        self.win.lift()
        self.win.grab_set()
        self.name_entry.focus_force()
    def _try_submit(self):
        name = self.name_var.get().strip()
        if not name:
            self.err_lbl.config(text='[!] Vui lòng nhập tên hiển thị.')
            return
        if '|' in name:
            self.err_lbl.config(text='[!] Tên không được chứa ký tự |.')
            return
        if len(name.encode(ENC)) > MAX_NAME:
            self.err_lbl.config(text=f'[!] Tên quá dài (tối đa {MAX_NAME} byte UTF-8).')
            return
        try:
            port = int(self.port_var.get().strip())
            if not 1024 <= port <= 65535:
                raise ValueError
        except ValueError:
            self.err_lbl.config(text='[!] Cổng TCP phải là số từ 1024 đến 65535.')
            return

        ok, err_msg = self.on_submit(name, port)
        if ok:
            self.result = (name, port)
            self.win.destroy()
        else:
            self.err_lbl.config(text=f'[!] {err_msg}')
            next_port = port + 1 if port < 65535 else 5000
            self.port_var.set(str(next_port))
    def _on_cancel(self):
        self.result = None
        self.win.destroy()

def main():
    try:       
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    root = tk.Tk()
    root.withdraw()
    ip = getip()
    ui = queue.Queue()
    emit = lambda ev, **data: ui.put((ev, data))
    threading.excepthook = lambda a: emit('error', text=f'Lỗi luồng {a.thread.name}: {a.exc_value}')
    started = {}
    def start_backend(name, port):
        directory = PeerDirectory(name, port, emit)
        node = ChatNode(name, port, directory, emit=emit)
        try:
            node.start()       # 1. Mở cổng TCP trước
        except OSError as e:
            return False, f'Cổng {port} đang bận ({e}). Thử cổng kế tiếp!'
        started['directory'] = directory
        started['node'] = node
        return True, ''
    login = LoginWindow(root, ip, start_backend)
    root.wait_window(login.win)
    if not login.result:
        root.destroy()
        return
    name, _port = login.result
    directory = started['directory']
    node = started['node']
    try:
        directory.start()
    except OSError as e:
        messagebox.showerror('Lỗi', f'Không bật được khám phá UDP: {e}')
        node.shutdown()
        root.destroy()
        return
    root.deiconify()
    ChatGUI(root, name, ip, directory, node, ui)
    root.mainloop()

if __name__ == '__main__':
    main()