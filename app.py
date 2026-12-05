#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""SysRGB 0.2 — painel de iluminação com descoberta e demonstração."""
from version import __version__
from privacy import shareable_snapshot
import argparse
import fcntl
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import queue
import threading
import time
from engine import Engine, error_text
from model import DEFAULT, settings, load_profile
from effects import EFFECTS, frame, parse_color

STATE = Path(os.environ.get('XDG_STATE_HOME', Path.home() / '.local/state')) / 'sysrgb'


def atomic_json(path, value):
    import tempfile
    path = Path(path)
    with tempfile.NamedTemporaryFile('w', dir=path.parent, encoding='utf-8', delete=False) as f:
        temp = Path(f.name)
        try:
            json.dump(value, f, indent=2, ensure_ascii=False)
            f.write('\n')
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            temp.unlink(missing_ok=True)
            raise
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


class Window:
    def __init__(self, engine):
        import tkinter as tk
        from tkinter import ttk
        self.tk, self.ttk = tk, ttk
        self.engine = engine
        self.configs = {}
        self.states = {}
        self.events = queue.Queue()
        self.stop = threading.Event()
        self.worker = None
        self.closing = False
        self.root = tk.Tk(className='SysRGB')
        self.root.title(f'SysRGB · {__version__}')
        self.root.geometry('1180x850')
        self.root.minsize(1050, 820)
        self.root.configure(bg='#101118')
        self.style = ttk.Style(self.root)
        self.style.theme_use('clam')
        self.style.configure('.', font=('Sans', 11), background='#171923', foreground='#eeeaf7', fieldbackground='#232635')
        self.style.configure('TFrame', background='#101118')
        self.style.configure('TLabel', background='#101118')
        self.style.configure('Muted.TLabel', foreground='#a1a8bc')
        self.style.configure('Title.TLabel', font=('Sans', 27, 'bold'), foreground='#c7b6f5')
        self.style.configure('TButton', padding=(12, 9), background='#292b3d', borderwidth=0)
        self.style.map('TButton', background=[('active', '#49405f')], foreground=[('disabled', '#777e91')])
        self.style.configure('Accent.TButton', background='#bca7ef', foreground='#191321')
        self.style.map('Accent.TButton', background=[('active', '#d3c2ff')])
        self.style.configure('Treeview', rowheight=39, background='#181b26', fieldbackground='#181b26', foreground='#edf0fa', borderwidth=0)
        self.style.map('Treeview', background=[('selected', '#39324e')])
        self.style.configure('TNotebook', background='#101118', borderwidth=0)
        self.style.configure('TNotebook.Tab', background='#232635', foreground='#b7bed0', padding=(16, 10))
        self.style.map('TNotebook.Tab', background=[('selected', '#39324e')], foreground=[('selected', '#e1d4ff')])
        self.style.map('TCombobox', fieldbackground=[('readonly', '#232635')], foreground=[('readonly', '#eeeaf7')], selectbackground=[('readonly', '#232635')], selectforeground=[('readonly', '#eeeaf7')])
        self.style.configure('Vertical.TScrollbar', background='#303348', troughcolor='#181b26', borderwidth=0, arrowcolor='#a1a8bc')
        self.style.layout('Treeview', [('Treeview.treearea', {'sticky': 'nswe'})])
        self.style.configure('Treeview.Heading', borderwidth=0, relief='flat', background='#222634', foreground='#b7bed0', padding=8)
        self.body = ttk.Frame(self.root, padding=24)
        self.body.pack(fill='both', expand=True)
        header = ttk.Frame(self.body)
        header.pack(fill='x')
        ttk.Label(header, text='SysRGB', style='Title.TLabel').pack(side='left')
        self.subtitle = tk.StringVar(value='Demonstração · dispositivos simulados' if engine.demo else 'Iluminação do seu computador')
        ttk.Label(header, textvariable=self.subtitle, style='Muted.TLabel').pack(side='left', padx=20)
        self.detect_button = ttk.Button(header, text='Detectar dispositivos', command=self.detect)
        self.detect_button.pack(side='right')
        notebook = ttk.Notebook(self.body)
        notebook.pack(fill='both', expand=True, pady=(20, 12))
        device_page = ttk.Frame(notebook, padding=14)
        diagnostic_page = ttk.Frame(notebook, padding=14)
        notebook.add(device_page, text='  Dispositivos e efeitos  ')
        notebook.add(diagnostic_page, text='  Diagnóstico  ')
        device_page.columnconfigure(0, weight=3)
        device_page.columnconfigure(1, weight=2)
        device_page.rowconfigure(1, weight=1)
        ttk.Label(device_page, text='Selecione os componentes', font=('Sans', 13, 'bold')).grid(row=0, column=0, sticky='w', pady=(0, 10))
        left = ttk.Frame(device_page)
        left.grid(row=1, column=0, sticky='nsew', padx=(0, 18))
        self.tree = ttk.Treeview(left, columns=('leds', 'mode', 'status'), show='tree headings', selectmode='extended')
        self.tree.heading('#0', text='Dispositivo / zona')
        self.tree.heading('leds', text='LEDs')
        self.tree.heading('mode', text='Controle')
        self.tree.heading('status', text='Estado')
        self.tree.column('#0', width=225, minwidth=140)
        self.tree.column('leds', width=55, stretch=False)
        self.tree.column('mode', width=100, stretch=False)
        self.tree.column('status', width=155)
        scroll = ttk.Scrollbar(left, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side='left', fill='both', expand=True)
        scroll.pack(side='right', fill='y')
        self.tree.bind('<<TreeviewSelect>>', self.selected)
        editor = ttk.Frame(device_page)
        editor.grid(row=0, column=1, rowspan=2, sticky='nsew')
        ttk.Button(editor, text='Guardar ajustes na seleção', command=self.assign).pack(side='bottom', fill='x', pady=(5, 0))
        ttk.Label(editor, text='Prévia da iluminação', font=('Sans', 13, 'bold')).pack(anchor='w')
        self.preview = tk.Canvas(editor, height=64, bg='#171923', highlightthickness=0)
        self.preview.pack(fill='x', pady=(10, 12))
        self.color = tk.StringVar(value=DEFAULT['color'])
        self.color_mode = tk.StringVar(value='RGB')
        ttk.Label(editor, text='Tipo de iluminação').pack(anchor='w')
        ttk.Combobox(editor, values=('RGB', 'ARGB'), state='readonly', textvariable=self.color_mode).pack(fill='x', pady=3)
        self.effect = tk.StringVar(value=DEFAULT['effect'])
        self.brightness = tk.IntVar(value=DEFAULT['brightness'])
        self.speed = tk.IntVar(value=DEFAULT['speed'])
        color_row = ttk.Frame(editor)
        color_row.pack(fill='x')
        ttk.Entry(color_row, textvariable=self.color, width=12).pack(side='left')
        ttk.Button(color_row, text='Escolher cor', command=self.choose_color).pack(side='left', padx=8)
        palette = ttk.Frame(editor)
        palette.pack(fill='x', pady=10)
        for color in ('#BCA7FF', '#53C9CA', '#ED90B6', '#FFA65A', '#6FD49A', '#FFFFFF'):
            tk.Button(palette, bg=color, activebackground=color, width=3, borderwidth=0,
                      command=lambda c=color: self.color.set(c)).pack(side='left', padx=(0, 5))
        ttk.Label(editor, text='Efeito').pack(anchor='w')
        ttk.Combobox(editor, values=EFFECTS, state='readonly', textvariable=self.effect).pack(fill='x', pady=5)
        scales = ttk.Frame(editor)
        scales.pack(fill='x', pady=(5, 0))
        for column, (label, variable, low, high) in enumerate([('Brilho (%)', self.brightness, 0, 100), ('Velocidade', self.speed, 1, 10)]):
            scales.columnconfigure(column, weight=1)
            group = ttk.Frame(scales)
            group.grid(row=0, column=column, sticky='ew', padx=(0, 8))
            ttk.Label(group, text=label).pack(anchor='w')
            tk.Scale(group, from_=low, to=high, variable=variable, orient='horizontal',
                     bg='#101118', fg='#eeeaf7', troughcolor='#303348', highlightthickness=0,
                     activebackground='#bca7ef').pack(fill='x')
        self.detail = tk.StringVar(value='Selecione um dispositivo para ver suas capacidades.')
        profiles = ttk.Frame(device_page)
        profiles.grid(row=2, column=0, columnspan=2, sticky='ew', pady=(14, 0))
        ttk.Button(profiles, text='Salvar cena…', command=self.save).pack(side='left')
        ttk.Button(profiles, text='Carregar cena…', command=self.load).pack(side='left', padx=6)
        ttk.Label(profiles, text='Ctrl + clique seleciona vários componentes', style='Muted.TLabel').pack(side='right')
        self.diagnostic = tk.Text(diagnostic_page, bg='#171923', fg='#d5daeb', insertbackground='white',
                                  relief='flat', wrap='word', font=('Monospace', 10))
        self.diagnostic.pack(fill='both', expand=True)
        ttk.Button(diagnostic_page, text='Exportar diagnóstico…', command=self.export).pack(anchor='e', pady=(12, 0))
        footer = ttk.Frame(self.body)
        footer.pack(side='bottom', fill='x')
        self.apply_button = ttk.Button(footer, text='Aplicar seleção', style='Accent.TButton', command=self.apply)
        self.apply_button.pack(side='left')
        self.scene_button = ttk.Button(footer, text='Aplicar cena guardada', command=lambda: self.apply(scene=True))
        self.scene_button.pack(side='left', padx=6)
        self.stop_button = ttk.Button(footer, text='Parar efeito', command=self.stop.set)
        self.stop_button.pack(side='left')
        ttk.Button(footer, text='Configurar LEDs…', command=self.configure_leds).pack(side='right')
        self.status = tk.StringVar(value='Prévia local. Clique em Detectar para iniciar a sessão de controle.')
        ttk.Label(self.body, textvariable=self.status, wraplength=1000, style='Muted.TLabel').pack(side='bottom', anchor='w', pady=(12, 8))
        notebook.pack_forget()
        notebook.pack(fill='both', expand=True, pady=(20, 12))
        self.root.protocol('WM_DELETE_WINDOW', self.close)
        self.root.after(80, self.poll)
        self.preview_after = self.root.after(60, self.animate)
        if engine.demo:
            self.root.after(150, self.detect)

    def busy(self):
        return self.worker is not None and self.worker.is_alive()

    def launch(self, job):
        if self.busy() or self.closing:
            return
        self.stop.clear()
        self.apply_button.state(['disabled'])
        self.scene_button.state(['disabled'])
        self.detect_button.state(['disabled'])
        def run():
            try:
                job()
            except Exception as error:
                logging.exception('Operação interrompida')
                self.events.put(('message', f'Falha: {error_text(error)}'))
            finally:
                self.events.put(('done', None))
        self.worker = threading.Thread(target=run)
        self.worker.start()

    def detect(self):
        if self.busy():
            return
        self.status.set('Detectando dispositivos e capacidades…')
        def job():
            self.engine.discover()
            self.events.put(('catalog', None))
        self.launch(job)

    def editor_settings(self):
        return settings(dict(color=self.color.get(), effect=self.effect.get(),
                             brightness=self.brightness.get(), speed=self.speed.get(), mode=self.color_mode.get()))

    def message_error(self, error):
        from tkinter import messagebox
        messagebox.showerror('SysRGB', str(error), parent=self.root)

    def assign(self):
        try:
            value = self.editor_settings()
            selection = self.tree.selection()
            if not selection:
                raise ValueError('Selecione um ou mais componentes.')
            for key in selection:
                self.configs[key] = dict(value)
            self.status.set(f'Ajustes guardados em {len(selection)} componente(s). Clique em Aplicar para enviar.')
            return True
        except Exception as error:
            self.message_error(error)
            return False

    def apply(self, scene=False):
        if self.busy():
            return
        if scene:
            plan = {key: dict(value) for key, value in self.configs.items()}
        else:
            if not self.assign():
                return
            plan = {key: dict(self.configs[key]) for key in self.tree.selection()}
        if not plan:
            self.message_error('Guarde os ajustes ou carregue uma cena primeiro.')
            return
        self.status.set('Aplicando iluminação…')
        self.launch(lambda: self.engine.run(plan, self.stop,
                    lambda key, state: self.events.put(('state', (key, state)))))

    def selected(self, _event=None):
        selection = self.tree.selection()
        if not selection:
            return
        target = next((t for t in self.engine.targets if t.id == selection[0]), None)
        if target:
            self.detail.set('ARGB por LED disponível' if target.addressable else 'RGB uniforme por componente / grupo')
        value = self.configs.get(selection[0], DEFAULT)
        self.color.set(value['color'])
        self.effect.set(value['effect'])
        self.color_mode.set(value.get('mode', 'RGB'))
        self.brightness.set(value['brightness'])
        self.speed.set(value['speed'])

    def choose_color(self):
        from tkinter.colorchooser import askcolor
        try:
            color = askcolor(self.color.get(), parent=self.root)[1]
            if color:
                self.color.set(color)
        except Exception as error:
            self.message_error(error)

    def save(self):
        from tkinter.filedialog import asksaveasfilename
        try:
            if self.tree.selection():
                if not self.assign():
                    return
            elif not self.configs:
                raise ValueError('Selecione componentes e guarde seus ajustes antes de salvar.')
            path = asksaveasfilename(parent=self.root, defaultextension='.json', initialfile='Minha cena.json',
                                     filetypes=[('Cena SysRGB', '*.json')])
            if path:
                atomic_json(path, {'version': 2, 'devices': self.configs})
                self.status.set('Cena salva com os ajustes guardados de cada componente.')
        except Exception as error:
            self.message_error(error)

    def load(self):
        from tkinter.filedialog import askopenfilename
        if self.busy():
            self.message_error('Pare o efeito antes de carregar uma cena.')
            return
        try:
            path = askopenfilename(parent=self.root, filetypes=[('Perfil SysRGB', '*.json')])
            if not path:
                return
            configs, missing = load_profile(json.loads(Path(path).read_text()), self.engine.targets)
            if not configs:
                raise ValueError('Nenhum componente do perfil corresponde ao inventário. Detecte os dispositivos primeiro.')
            self.configs = configs
            self.tree.selection_set(*configs.keys())
            self.selected()
            self.status.set(f'Cena carregada, sem aplicação automática. {len(missing)} componente(s) ausente(s).')
        except Exception as error:
            self.message_error(error)

    def configure_leds(self):
        from tkinter.simpledialog import askinteger
        if self.busy():
            self.message_error('Pare o efeito antes de configurar LEDs.')
            return
        chosen = self.tree.selection()
        if len(chosen) != 1:
            self.message_error('Selecione apenas a zona ARGB conectada ao cooler.')
            return
        target = next(t for t in self.engine.targets if t.id == chosen[0])
        if target.zone is None or not target.addressable:
            self.message_error('Escolha uma zona ARGB, por exemplo JRAINBOW1 ou JRAINBOW2.')
            return
        count = askinteger('LEDs do conector', f'{target.name}\nInforme a quantidade física de LEDs ligados nesta entrada (máximo {target.led_max}).',
                           parent=self.root, minvalue=1, maxvalue=target.led_max, initialvalue=max(1, target.leds))
        if count is not None:
            def job():
                self.engine.configure_zone(target.id, count)
                self.events.put(('catalog', None))
            self.launch(job)

    def export(self):
        from tkinter.filedialog import asksaveasfilename
        if self.busy():
            self.message_error('Pare o efeito ou aguarde a detecção antes de exportar.')
            return
        path = asksaveasfilename(parent=self.root, initialfile='sysrgb-diagnostico.json', defaultextension='.json')
        if path:
            try:
                atomic_json(path, shareable_snapshot(self.engine.snapshot()))
            except Exception as error:
                self.message_error(error)

    def poll(self):
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == 'catalog':
                    self.tree.delete(*self.tree.get_children())
                    ids = {t.id for t in self.engine.targets}
                    self.configs = {key: value for key, value in self.configs.items() if key in ids}
                    for t in self.engine.targets:
                        self.tree.insert('', 'end', iid=t.id, text=t.name,
                                         values=(t.leds, 'RGB / ARGB' if t.addressable else 'RGB', 'Sem LEDs' if not t.leds else 'Simulado' if self.engine.demo else 'Detectado'))
                    self.diagnostic.delete('1.0', 'end')
                    self.diagnostic.insert('end', json.dumps(self.engine.snapshot(), indent=2, ensure_ascii=False))
                    self.status.set(f'{len(ids)} componentes disponíveis. ' + (' | '.join(self.engine.warnings) or 'Selecione os componentes para aplicar.'))
                elif kind == 'state':
                    key, state = value
                    if self.tree.exists(key):
                        self.tree.set(key, 'status', state)
                        self.states[key] = state
                        if self.engine.errors:
                            self.status.set('Falha de controle: ' + self.engine.errors[-1]['error'] + '. Consulte Diagnóstico; Detectar reconstrói a conexão.')
                        else:
                            self.status.set(f'{self.tree.item(key, "text")}: {state}')
                elif kind == 'done':
                    self.diagnostic.delete('1.0', 'end')
                    self.diagnostic.insert('end', json.dumps(self.engine.snapshot(), indent=2, ensure_ascii=False))
                elif kind == 'message':
                    self.status.set(value)
        except queue.Empty:
            pass
        if not self.busy():
            if self.closing:
                self.engine.close()
                self.root.destroy()
                return
            self.apply_button.state(['!disabled'])
            self.scene_button.state(['!disabled'])
            self.detect_button.state(['!disabled'])
        self.root.after(80, self.poll)

    def animate(self):
        try:
            value = self.editor_settings()
            count = 24 if value['mode'] == 'ARGB' else 1
            colors = frame(value['effect'], parse_color(value['color']), count,
                           time.monotonic() / (14 - value['speed']), value['brightness'] / 100)
            if count == 1:
                colors *= 24
            width = max(self.preview.winfo_width(), 220)
            self.preview.delete('all')
            for i, rgb in enumerate(colors):
                color = '#' + ''.join(f'{v:02x}' for v in rgb)
                x = 14 + i * (width - 28) / len(colors)
                self.preview.create_oval(x, 12, x + (width - 28) / len(colors) * 0.7, 36,
                                         fill=color, outline='')
            self.preview.create_text(14, 52, text=self.detail.get(), fill='#9fa8bd', anchor='w', font=('Sans', 9))
        except ValueError:
            pass
        if not self.closing:
            self.preview_after = self.root.after(60, self.animate)

    def close(self):
        self.closing = True
        self.root.after_cancel(self.preview_after)
        self.stop.set()
        self.status.set('Encerrando comunicação…')

    def run(self):
        self.root.mainloop()


def main():
    parser = argparse.ArgumentParser(description=f'SysRGB {__version__} · iluminação Linux')
    parser.add_argument('--version', action='version', version=__version__)
    parser.add_argument('--verificar-atualizacoes', action='store_true', help='consulta a última release pública, sem acessar hardware')
    parser.add_argument('--demo', action='store_true', help='interface com dispositivos simulados')
    parser.add_argument('--inventario', action='store_true', help='exporta inventário JSON ao terminal')
    parser.add_argument('--openrgb', help='caminho do executável OpenRGB')
    args, legacy = parser.parse_known_args()
    if args.verificar_atualizacoes:
        from updates import check_release
        print(json.dumps(check_release(), ensure_ascii=False, indent=2))
        return
    if legacy:
        import sys
        from main import main as legacy_main
        if args.demo or args.inventario or args.openrgb:
            parser.error('Use as opções novas separadamente dos comandos antigos.')
        legacy_main()
        return
    STATE.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    handler = RotatingFileHandler(STATE / 'sysrgb-v02.log', maxBytes=2_000_000, backupCount=3)
    handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(message)s'))
    logger.addHandler(handler)
    engine = Engine(args.demo, args.openrgb)
    lock_name = 'demo.lock' if args.demo else 'instance.lock'
    with (STATE / lock_name).open('w') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.exit(1, 'Já existe uma instância do SysRGB nesse modo.\n')
        try:
            if args.inventario:
                engine.discover()
                print(json.dumps(shareable_snapshot(engine.snapshot()), indent=2, ensure_ascii=False))
            else:
                Window(engine).run()
        finally:
            engine.close()


if __name__ == '__main__':
    main()
