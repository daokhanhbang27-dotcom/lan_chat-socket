# gui.py
import queue
import threading
import time
import tkinter as tk
from tkinter import ttk, filedialog

LIGHT_THEMES = {
    'Xanh Bầu Trời': {
        'chat_bg': '#AEE4FF',
        'list_bg': '#E8F7FF',
        'panel_bg': '#D6F0FF',
        'input_bg': '#FFFFFF',
        'text_fg': '#0F2942',
        'self_fg': '#0B3D91',
        'peer_fg': '#0F2942',
        'sys_fg': '#2E5975',
        'err_fg': '#B91C1C',
        'err_bg': '#FFE4E6',
        'file_fg': '#065F46',
        'file_bg': '#D1FAE5',
        'accent': '#2563EB',
        'select_bg': '#C4EBFF',
        'border': '#7DD3FC',
    },
    'Xanh Dương': {
        'chat_bg': '#6A9CFD',
        'list_bg': '#EBF2FF',
        'panel_bg': '#DAE7FF',
        'input_bg': '#FFFFFF',
        'text_fg': '#0A1628',
        'self_fg': '#FFFFFF',
        'peer_fg': '#0A1628',
        'sys_fg': '#1E293B',
        'err_fg': '#B91C1C',
        'err_bg': '#FFE4E6',
        'file_fg': '#065F46',
        'file_bg': '#D1FAE5',
        'accent': '#1D4ED8',
        'select_bg': '#C7DCFF',
        'border': '#60A5FA',
    },
    'Hồng Pastel': {
        'chat_bg': '#FFB8D0',
        'list_bg': '#FFF0F5',
        'panel_bg': '#FFE0EB',
        'input_bg': '#FFFFFF',
        'text_fg': '#3B1222',
        'self_fg': '#831843',
        'peer_fg': '#2D121D',
        'sys_fg': '#6B354B',
        'err_fg': '#B91C1C',
        'err_bg': '#FFF1F2',
        'file_fg': '#065F46',
        'file_bg': '#E6F9F0',
        'accent': '#DB2777',
        'select_bg': '#FFD1E1',
        'border': '#F9A8D4',
    },
    'Hồng Phấn': {
        'chat_bg': '#FEE5E1',
        'list_bg': '#FFF7F5',
        'panel_bg': '#FCECE9',
        'input_bg': '#FFFFFF',
        'text_fg': '#38211E',
        'self_fg': '#9A3412',
        'peer_fg': '#2E1A18',
        'sys_fg': '#78524D',
        'err_fg': '#C81E1E',
        'err_bg': '#FFE4E6',
        'file_fg': '#046C4E',
        'file_bg': '#D1FAE5',
        'accent': '#EA580C',
        'select_bg': '#FAD4CE',
        'border': '#FECACA',
    },
    'Cam Đào': {
        'chat_bg': '#FFBFB3',
        'list_bg': '#FFF3F0',
        'panel_bg': '#FFE3DD',
        'input_bg': '#FFFFFF',
        'text_fg': '#3B1B15',
        'self_fg': '#8A2C17',
        'peer_fg': '#2B1410',
        'sys_fg': '#6E3D34',
        'err_fg': '#B91C1C',
        'err_bg': '#FFF1F2',
        'file_fg': '#065F46',
        'file_bg': '#E6F9F0',
        'accent': '#D95D48',
        'select_bg': '#FFD2C9',
        'border': '#FCA5A5',
    },
}

DARK_THEME = {
    'chat_bg': '#1E1F22',
    'list_bg': '#2B2D31',
    'panel_bg': '#232428',
    'input_bg': '#383A40',
    'text_fg': '#F2F3F5',
    'self_fg': '#7DD3FC',
    'peer_fg': '#F2F3F5',
    'sys_fg': '#949BA4',
    'err_fg': '#FCA5A5',
    'err_bg': '#451A1A',
    'file_fg': '#6EE7B7',
    'file_bg': '#133A2E',
    'accent': '#6A9CFD',
    'select_bg': '#3F4248',
    'border': '#4E5058',
}

FONT_FAMILIES = ('Segoe UI', 'Arial', 'Tahoma', 'Verdana', 'Consolas')
FONT_SIZES = ('9', '10', '11', '12', '13', '14')

class ChatGUI:
    def __init__(self, root, name, ip, directory, node, uiqueue):
        #cái này t đang gán lại
        self.root = root
        self.name = name
        self.directory = directory
        self.node = node
        self.q = uiqueue
        self.current = None
        #Giao diện
        self.dark_mode_var = tk.BooleanVar(value=False)
        self.theme_name_var = tk.StringVar(value='Hồng Phấn')
        self.font_family_var = tk.StringVar(value='Segoe UI')
        self.font_size_var = tk.StringVar(value='10')
        #có typing là biến liên quan đến cái hiện chấm hết á
        self._is_typing_sent = False
        self._last_typing_sent = 0.0
        self._typing_stop_job = None  #3s tắt typing phía gửi
        self._typing_hide_job = None  #5s ẩn nhãn typing phía nhận
        self._typing_dot_job = None  #này hiệu ứng 3 chấm khi typing
        self.root.title(f'LAN Chat - {name} ({ip})')
        self.root.geometry('760x500')
        self.root.minsize(720, 460)
        self.root.protocol('WM_DELETE_WINDOW', self.on_close)
        self.style = ttk.Style()
        try:
            self.style.theme_use('clam')
        except tk.TclError:
            pass
        self._settingsUI()
        self._apply_theme()
        self.show('[*] Gõ /help để xem danh sách lệnh. Nhấp đúp tên mà bạn muốn chat trong danh sách bên trái để chat.')
        self.entry.focus_set()
        self._poll()
    def _current_theme(self):
        if self.dark_mode_var.get():
            return DARK_THEME
        return LIGHT_THEMES.get(self.theme_name_var.get(), LIGHT_THEMES['Hồng Phấn'])
    def _font(self, delta=0, bold=False, italic=False):
        fam = self.font_family_var.get()
        size = max(8, int(self.font_size_var.get()) + delta)
        weight = 'bold' if bold else 'normal'
        slant = 'italic' if italic else 'roman'
        return (fam, size, weight, slant)
    def _settingsUI(self):
        #Thanh công cụ - góc trên
        self.toolbar = tk.Frame(self.root, padx=8, pady=6)
        self.toolbar.pack(fill='x')
        self.dark_chk = tk.Checkbutton(
            self.toolbar,
            text='🌙 Dark Mode',
            variable=self.dark_mode_var,
            command=self._on_dark_mode_toggle,
            cursor='hand2',
        )
        self.dark_chk.pack(side='left', padx=(0, 10))
        self.lbl_theme = tk.Label(self.toolbar, text='Theme nền:')
        self.lbl_theme.pack(side='left', padx=(0, 4))
        self.theme_cb = ttk.Combobox(
            self.toolbar,
            textvariable=self.theme_name_var,
            values=tuple(LIGHT_THEMES.keys()),
            state='readonly',
            width=14,
        )
        self.theme_cb.pack(side='left', padx=(0, 12))
        self.theme_cb.bind('<<ComboboxSelected>>', lambda e: self._apply_theme())
        self.lbl_font = tk.Label(self.toolbar, text='Font:')
        self.lbl_font.pack(side='left', padx=(0, 4))
        self.font_cb = ttk.Combobox(
            self.toolbar,
            textvariable=self.font_family_var,
            values=FONT_FAMILIES,
            state='readonly',
            width=11,
        )
        self.font_cb.pack(side='left', padx=(0, 8))
        self.font_cb.bind('<<ComboboxSelected>>', lambda e: self._apply_theme())
        self.lbl_size = tk.Label(self.toolbar, text='Cỡ:')
        self.lbl_size.pack(side='left', padx=(0, 4))
        self.size_cb = ttk.Combobox(
            self.toolbar,
            textvariable=self.font_size_var,
            values=FONT_SIZES,
            state='readonly',
            width=4,
        )
        self.size_cb.pack(side='left')
        self.size_cb.bind('<<ComboboxSelected>>', lambda e: self._apply_theme())
        #Kéo dãn hai bên cột
        self.main_pane = tk.PanedWindow(self.root, orient='horizontal',sashwidth=5, bd=0)
        self.main_pane.pack(fill='both', expand=True, padx=6, pady=6)
        #Cột trái: danh sách bạn kèm trạng thái, trạng thái cá nhân
        self.left_frame = tk.Frame(self.main_pane, width=210, padx=6, pady=6)
        self.main_pane.add(self.left_frame, minsize=180)
        self.lbl_peers = tk.Label(self.left_frame, text='Danh sách kết nối', anchor='w')
        self.lbl_peers.pack(fill='x', pady=(0, 4))
        self.status_frame = tk.Frame(self.left_frame)
        self.status_frame.pack(side='bottom', fill='x')
        peer_wrap = tk.Frame(self.left_frame)
        peer_wrap.pack(fill='both', expand=True, pady=(0, 6))
        self.peer_canvas = tk.Canvas(peer_wrap, height=1, highlightthickness=1, bd=0)
        peer_scroll = ttk.Scrollbar(peer_wrap, orient='vertical', command=self.peer_canvas.yview)
        self.peer_inner = tk.Frame(self.peer_canvas)
        self.peer_inner.bind(
            '<Configure>',
            lambda e: self.peer_canvas.configure(scrollregion=self.peer_canvas.bbox('all')),
        )
        self._peer_win = self.peer_canvas.create_window((0, 0), window=self.peer_inner, anchor='nw')
        self.peer_canvas.bind(
            '<Configure>',
            lambda e: self.peer_canvas.itemconfig(self._peer_win, width=e.width),
        )
        self.peer_canvas.configure(yscrollcommand=peer_scroll.set)
        self.peer_canvas.pack(side='left', fill='both', expand=True)
        peer_scroll.pack(side='right', fill='y')
        self.my_dot = tk.Label(self.status_frame, text='●', fg='#22C55E')
        self.my_dot.pack(side='left', padx=(0, 4))
        self.lbl_status = tk.Label(self.status_frame, text='Trạng thái:')
        self.lbl_status.pack(side='left')
        self.status_var = tk.StringVar(value='online')
        self.status_cb = ttk.Combobox(
            self.status_frame,
            textvariable=self.status_var,
            values=('online', 'away'),
            state='readonly',
            width=9,
        )
        self.status_cb.pack(side='right')
        self.status_cb.bind('<<ComboboxSelected>>', self._on_status_change)
        #Cột phải: tiêu đề chat, khung chat, ô nhập
        self.right_frame = tk.Frame(self.main_pane, padx=6, pady=6)
        self.main_pane.add(self.right_frame, minsize=380)
        self.header_frame = tk.Frame(self.right_frame)
        self.header_frame.pack(fill='x', pady=(0, 4))
        self.chat_header = tk.Label(self.header_frame, text='Chưa kết nối với ai', anchor='w')
        self.chat_header.pack(side='left')
        self.typing_label = tk.Label(self.header_frame, text='', anchor='e')
        self.typing_label.pack(side='right')

        self.input_frame = tk.Frame(self.right_frame)
        self.input_frame.pack(side='bottom', fill='x')
        self.btn_file = tk.Button(
            self.input_frame, text='Tải lên file', command=self._choose_file,
            relief='flat', padx=10, pady=5, cursor='hand2',
        )
        self.btn_file.pack(side='right', anchor='s')

        self.btn_send = tk.Button(
            self.input_frame, text='Gửi', command=self.handle_input,
            relief='flat', padx=14, pady=5, cursor='hand2',
        )
        self.btn_send.pack(side='right', padx=(0, 4), anchor='s')
        self.entry = tk.Text(
            self.input_frame, width=1, height=1, wrap='word', padx=8, pady=6, relief='flat', highlightthickness=1,
        )
        self.entry.pack(side='left', fill='x', expand=True, padx=(0, 6))
        self.entry.bind('<Return>', self._on_enter_pressed)
        self.entry.bind('<Shift-Return>', self._on_shift_enter)
        self.entry.bind('<KeyRelease>', self._on_key_release)

    
        self.progress = ttk.Progressbar(self.right_frame, mode='determinate', maximum=100)
        self.progress.pack(side='bottom', fill='x', pady=(0, 6))

        self.progress_label = tk.Label(self.right_frame, text='', anchor='w')
        self.progress_label.pack(side='bottom', fill='x')
        text_frame = tk.Frame(self.right_frame)
        text_frame.pack(fill='both', expand=True, pady=(4, 4))
        self.text = tk.Text(
            text_frame,
            height=1,
            state='disabled',
            wrap='word',
            padx=10,
            pady=8,
            relief='flat',
            highlightthickness=1,
            spacing1=2,
            spacing3=4,
        )
        scrollbar = ttk.Scrollbar(text_frame, command=self.text.yview)
        self.text.configure(yscrollcommand=scrollbar.set)
        self.text.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')

        self.root.bind('<Control-o>', lambda e: self._choose_file())
    def _on_dark_mode_toggle(self):
        if self.dark_mode_var.get():
            self.theme_cb.config(state='disabled')
        else:
            self.theme_cb.config(state='readonly')
        self._apply_theme()
    def _apply_theme(self):
        t = self._current_theme()
        base_font = self._font()
        bold_font = self._font(bold=True)
        small_font = self._font(delta=-1)
        italic_font = self._font(delta=-1, italic=True)
        self.root.config(bg=t['panel_bg'])
        self.main_pane.config(bg=t['border'])
        for w in (self.toolbar, self.left_frame, self.right_frame,
                  self.status_frame, self.header_frame, self.input_frame):
            w.config(bg=t['panel_bg'])
        for lbl in (self.lbl_theme, self.lbl_font, self.lbl_size,
                    self.lbl_status, self.progress_label):
            lbl.config(bg=t['panel_bg'], fg=t['text_fg'], font=small_font)
        self.lbl_peers.config(bg=t['panel_bg'], fg=t['text_fg'], font=bold_font)
        self.chat_header.config(bg=t['panel_bg'], fg=t['text_fg'], font=bold_font)
        self.typing_label.config(bg=t['panel_bg'], fg=t['sys_fg'], font=italic_font)
        self.my_dot.config(bg=t['panel_bg'], font=base_font)
        self.dark_chk.config(
            bg=t['panel_bg'], fg=t['text_fg'],
            activebackground=t['panel_bg'], activeforeground=t['text_fg'],
            selectcolor=t['input_bg'], font=small_font,
        )
        self.peer_canvas.config(bg=t['list_bg'], highlightbackground=t['border'])
        self.peer_inner.config(bg=t['list_bg'])
        self.text.config(
            bg=t['chat_bg'], fg=t['text_fg'],
            insertbackground=t['text_fg'],
            highlightbackground=t['border'], highlightcolor=t['accent'],
            font=base_font,
        )
        #Màu tin nhắn
        self.text.tag_configure('self', foreground=t['self_fg'], font=bold_font)
        self.text.tag_configure('peer', foreground=t['peer_fg'], font=base_font)
        self.text.tag_configure('sys', foreground=t['sys_fg'], font=italic_font)
        self.text.tag_configure('error', foreground=t['err_fg'], background=t['err_bg'], font=bold_font)
        self.text.tag_configure('file', foreground=t['file_fg'], background=t['file_bg'], font=bold_font)
        self.entry.config(
            bg=t['input_bg'], fg=t['text_fg'],
            insertbackground=t['text_fg'],
            highlightbackground=t['border'], highlightcolor=t['accent'],
            font=base_font,
        )
        self.btn_send.config(
            bg=t['accent'], fg='#FFFFFF',
            activebackground=t['accent'], activeforeground='#FFFFFF',
            font=bold_font,
        )
        self.btn_file.config(
            bg=t['list_bg'], fg=t['text_fg'],
            activebackground=t['select_bg'], activeforeground=t['text_fg'],
            font=base_font,
        )
        self.style.configure(
            'Horizontal.TProgressbar',
            troughcolor=t['list_bg'],
            background=t['accent'],
            bordercolor=t['border'],
            lightcolor=t['accent'],
            darkcolor=t['accent'],
        )
        self.style.configure(
            'TCombobox',
            fieldbackground=t['input_bg'],
            background=t['list_bg'],
            foreground=t['text_fg'],
            arrowcolor=t['text_fg'],
            bordercolor=t['border'],
        )
        self.style.map(
            'TCombobox',
            fieldbackground=[('readonly', t['input_bg']), ('disabled', t['panel_bg'])],
            foreground=[('readonly', t['text_fg']), ('disabled', t['sys_fg'])],
        )
        self.style.configure(
            'Vertical.TScrollbar',
            troughcolor=t['list_bg'],
            background=t['panel_bg'],
            bordercolor=t['border'],
            arrowcolor=t['text_fg'],
        )
        self.root.option_add('*TCombobox*Listbox.background', t['input_bg'])
        self.root.option_add('*TCombobox*Listbox.foreground', t['text_fg'])
        self.root.option_add('*TCombobox*Listbox.selectBackground', t['accent'])
        self.root.option_add('*TCombobox*Listbox.selectForeground', '#FFFFFF')
        self.refresh_peers()
        self._adjust_input_height()
    def show(self, line, tag='peer'):
        at_bottom = self.text.yview()[1] >= 0.999   #đang xem ở cuối thì mới tự cuộn
        self.text.config(state='normal')
        self.text.insert('end', line + '\n', tag)
        if at_bottom or tag == 'self':
            self.text.see('end')
        self.text.config(state='disabled')
    def _clear_chat(self):
        self.text.config(state='normal')
        self.text.delete('1.0', 'end')
        self.text.config(state='disabled')
    def _poll(self):
        try:
            while True:
                ev, data = self.q.get_nowait()
                handler = getattr(self, 'on_' + ev, None)
                if handler:
                    try:
                        handler(**data)
                    except Exception as e:
                        self.show(f'[!] Lỗi giao diện: {e}', tag='error')
        except queue.Empty:
            pass
        self.root.after(100, self._poll)
    #Tự bành chướng lãnh địa ô chat
    def _adjust_input_height(self):
        res = self.entry.count('1.0', 'end-1c', 'displaylines')
        lines = res[0] if res else 1
        raw = self.entry.get('1.0', 'end-1c')
        if raw.endswith('\n'):
            lines += 1
        new_h = max(1, min(5, lines))
        if int(self.entry.cget('height')) != new_h:
            self.entry.config(height=new_h)
    def _on_enter_pressed(self, event):
        self.handle_input()
        return 'break'
    def _on_shift_enter(self, event):
        self.root.after_idle(self._adjust_input_height)
        return None
    #Phần chính xử lý nhập (Mệt rồi)
    def handle_input(self, event=None):
        text = self.entry.get('1.0', 'end-1c').strip()
        self.entry.delete('1.0', 'end')
        self.entry.config(height=1)
        self._notify_stop_typing()
        if not text:
            return
        if not text.startswith('/'):
            if self.current:
                self.node.send_message(text)
                self.show(f'[Bạn] {text}', tag='self')
            else:
                self.show('[*] Chưa chat với ai. Dùng /list để hiện danh sách chat rồi gõ /chat <tên|số>', tag='sys')
            return
        cmd, _, arg = text.partition(' ')
        arg = arg.strip()
        if cmd == '/list':
            peers = self.directory.get_peers()
            if not peers:
                self.show('[*] Chưa có ai online cả.', tag='sys')
            for i, p in enumerate(peers, 1):
                self.show(f'  {i}. {p.name}  {p.ip}:{p.tcp_port}  [{p.status}]', tag='sys')
        elif cmd == '/chat':
            if not arg:
                self.show('[!] Cú pháp để nhắn tin: /chat <tên|số>', tag='error')
                return
            peer = self.directory.find(arg)
            if peer is None:
                self.show('[!] Không có người bạn này. Hãy gõ /list để xem danh sách bạn bè kết nối để chat', tag='error')
            else:
                threading.Thread(target=self.node.open_chat, args=(peer.name,), daemon=True).start()
        elif cmd == '/send':
            if not arg:
                self.show('[!] Cú pháp: /send <đường dẫn file chi tiết>', tag='error')
                return
            self.node.send_file(arg.strip('"\''))
        elif cmd == '/leave':
            self.node.leave()
        elif cmd == '/status':
            if arg in ('online', 'away'):
                self.status_var.set(arg)
                self._on_status_change()
            else:
                self.show('[!] Cú pháp: /status <online|away>', tag='error')
        elif cmd == '/help':
            self.show('Danh sách các lệnh: /list | /chat <tên|số> | /send <file> | /leave | /status <online|away> | /help | /quit', tag='sys')
        elif cmd == '/quit':
            self.on_close()
        else:
            self.show(f'[!] Lệnh không hợp lệ: {cmd}. Gõ /help để xem danh sách lệnh.', tag='error')
    def _open_peer_chat(self, peer_name):
        if peer_name != self.current:
            threading.Thread(target=self.node.open_chat, args=(peer_name,), daemon=True).start()
    def _on_status_change(self, event=None):
        st = self.status_var.get()
        self.my_dot.config(fg='#22C55E' if st == 'online' else '#9CA3AF')
        self.directory.set_status(st)
        self.show(f'[*] Trạng thái của bạn: {st}', tag='sys')
    def _choose_file(self):
        if not self.current:
            self.show('[*] Chọn người cần gửi file trước (nhấp đúp tên bên trái hoặc /chat).', tag='sys')
            return
        path = filedialog.askopenfilename()
        if path:
            self.node.send_file(path)
    def refresh_peers(self):
        t = self._current_theme()
        base_font = self._font()
        small_bold = self._font(delta=-1, bold=True)

        for child in self.peer_inner.winfo_children():
            child.destroy()
        unread = self.node.unread_counts()
        self._peer_cache = self.directory.get_peers()
        if not self._peer_cache:
            empty = tk.Label(
                self.peer_inner, text='Chưa có ai trong LAN...',
                bg=t['list_bg'], fg=t['sys_fg'], font=self._font(delta=-1, italic=True),
                pady=10,
            )
            empty.pack(fill='x')
            return
        for i, p in enumerate(self._peer_cache, 1):
            is_cur = (p.name == self.current)
            row_bg = t['select_bg'] if is_cur else t['list_bg']
            row = tk.Frame(self.peer_inner, bg=row_bg, padx=6, pady=5, cursor='hand2')
            row.pack(fill='x', pady=1)
            #Xanh là onl, xám là away
            dot_color = '#22C55E' if p.status == 'online' else '#9CA3AF'
            dot = tk.Label(row, text='●', bg=row_bg, fg=dot_color, font=base_font)
            dot.pack(side='left', padx=(0, 6))

            name_lbl = tk.Label(
                row, text=f'{i}. {p.name}', bg=row_bg, fg=t['text_fg'],
                font=self._font(bold=is_cur), anchor='w',
            )
            name_lbl.pack(side='left', fill='x', expand=True)
            widgets = [row, dot, name_lbl]
            if p.name in unread:
                badge = tk.Label(
                    row, text=f' {unread[p.name]} ',
                    bg=t['err_fg'], fg='#FFFFFF', font=small_bold,
                )
                badge.pack(side='right', padx=(4, 0))
                widgets.append(badge)
            for w in widgets:
                w.bind('<Double-Button-1>', lambda e, n=p.name: self._open_peer_chat(n))
    #TYPING - MINH ĐỌC SƠ CÁI NÀY DÙM T
    def _on_key_release(self, event):
        self._adjust_input_height()
        if not event.char and event.keysym not in ('BackSpace', 'Delete'):
            return                                   # phím điều khiển, không phải đang gõ
        if not self.current or not hasattr(self.node, 'send_typing'):
            return
        content = self.entry.get('1.0', 'end-1c').strip()
        if not content or content.startswith('/'):
            self._notify_stop_typing()
            return
        if self._typing_stop_job is not None:
            self.root.after_cancel(self._typing_stop_job)
        self._typing_stop_job = self.root.after(3000, self._notify_stop_typing)
        now = time.monotonic()
        if not self._is_typing_sent or (now - self._last_typing_sent >= 2.0):
            self._is_typing_sent = True
            self._last_typing_sent = now
            self.node.send_typing(True)
    def _notify_stop_typing(self):
        if self._typing_stop_job is not None:
            self.root.after_cancel(self._typing_stop_job)
            self._typing_stop_job = None
        if self._is_typing_sent:
            self._is_typing_sent = False
            if hasattr(self.node, 'send_typing'):
                self.node.send_typing(False)
    def _reset_typing(self):
        # đổi hoặc đóng chat: bỏ trạng thái đang soạn của cuộc chat cũ
        if self._typing_stop_job is not None:
            self.root.after_cancel(self._typing_stop_job)
            self._typing_stop_job = None
        self._is_typing_sent = False
        self._hide_typing_label()
    def _animate_typing(self, name, step=0):
        dots = ('● ○ ○', '○ ● ○', '○ ○ ●')[step % 3]
        self.typing_label.config(text=f'{name} đang soạn tin {dots}')
        self._typing_dot_job = self.root.after(400, self._animate_typing, name, step + 1)
    def _hide_typing_label(self):
        if self._typing_hide_job is not None:
            self.root.after_cancel(self._typing_hide_job)
            self._typing_hide_job = None
        if self._typing_dot_job is not None:
            self.root.after_cancel(self._typing_dot_job)
            self._typing_dot_job = None
        self.typing_label.config(text='')
    #Xử lý UI
    def on_peer_online(self, peer):
        self.refresh_peers()
        self.show(f'[+] {peer.name} online ({peer.ip})', tag='sys')
    def on_peer_offline(self, peer):
        self.refresh_peers()
        self.show(f'[-] {peer.name} offline', tag='sys')
    def on_peer_status(self, peer):
        self.refresh_peers()
        self.show(f'[*] {peer.name} đổi trạng thái thành {peer.status}', tag='sys')
    def on_chat_request(self, name):
        self.show(f'[*] {name} muốn chat với bạn, gõ /chat {name} để trả lời.', tag='sys')
    def on_chat_opened(self, name, history, unread):
        self.current = name
        self._reset_typing()
        self.chat_header.config(text=f'💬 Đang chat với: {name}')
        self._clear_chat()
        self.show(f'[*] Đã mở chat với {name} ({unread} tin chưa đọc)', tag='sys')
        for sender, msg in history:
            if sender == self.name:
                self.show(f'[Bạn] {msg}', tag='self')
            else:
                self.show(f'[{sender}] {msg}', tag='peer')
        self.refresh_peers()
        self.entry.focus_set()
    def on_message(self, name, text):
        if name == self.current:
            self._hide_typing_label()
            self.show(f'[{name}] {text}', tag='peer')
    def on_typing(self, name, is_typing):
        if name != self.current:
            return
        self._hide_typing_label()
        if is_typing:
            self._animate_typing(name)
            self._typing_hide_job = self.root.after(5000, self._hide_typing_label)
    def on_unread(self, name, count):
        self.refresh_peers()
        self.show(f'[*] Tin nhắn mới từ {name} ({count} chưa đọc)', tag='sys')
    def on_chat_closed(self, name, reason):
        if self.current == name:
            self.current = None
            self._reset_typing()
            self.chat_header.config(text='Chưa kết nối với ai')
        self.refresh_peers() #làm mới để xóa số tin chưa đọc cũ
        if reason == 'bye':
            self.show(f'[*] {name} rời cuộc trò chuyện', tag='sys')
        elif reason == 'lost':
            self.show(f'[!] Mất kết nối với {name}', tag='error')
        else:
            self.show(f'[*] Đã rời cuộc trò chuyện với {name}', tag='sys')
    def on_file_progress(self, name, filename, percent, direction):
        action = 'Đang gửi' if direction == 'send' else 'Đang nhận'
        self.progress_label.config(text=f'📁 {action} {filename}: {percent}%')
        self.progress['value'] = percent
    def on_file_done(self, name, filename, path, direction):
        self.progress['value'] = 0
        self.progress_label.config(text='')
        action = 'Gửi xong' if direction == 'send' else 'Đã nhận'
        self.show(f'[File] {action} {filename} ({path})', tag='file')
    def on_file_error(self, name, filename, reason, direction):
        self.progress['value'] = 0
        self.progress_label.config(text='')
        self.show(f'[! File] Lỗi {filename}: {reason}', tag='error')
    def on_error(self, text):
        self.show(f'[!] {text}', tag='error')
    def on_info(self, text):
        self.show(f'[*] {text}', tag='sys')
    def on_close(self):
        if getattr(self, '_closing', False):
            return
        self._closing = True
        try:
            self._notify_stop_typing()
            self.node.shutdown()
            self.directory.stop()
        except Exception as e: #lỗi khi dọn dẹp cũng không được giữ cửa sổ lại
            print('Lỗi khi đóng:', e)
        finally:
            self.root.destroy()
