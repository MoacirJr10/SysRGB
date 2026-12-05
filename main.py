#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""SysRGB — interface local para controlar iluminação (não refrigeração)."""
import argparse
import json
import logging
import queue
import threading
import time
from pathlib import Path
from drivers.lianli import LianLi, PORTS, find_device
from drivers.sdk import SDK, TARGETS, STATIC_TARGETS
from effects import EFFECTS, parse_color, frame

FANS = tuple(f'Ventoinhas — porta {p}' for p in PORTS)
ALL = FANS + TARGETS
DEFAULT_TARGETS = FANS + TARGETS[:3]
GUI_TARGETS = DEFAULT_TARGETS
STATE = Path.home()/'.local/state/sysrgb'

class Controller:
    def __init__(self):
        self.fans=LianLi(); self.sdk=SDK()
    def run(self, settings, stop, notify):
        targets=settings['targets']; effect=settings['effect']
        base=parse_color(settings['color']); brightness=settings['brightness']/100
        speed=settings['speed']; sdk_targets=[t for t in targets if t in TARGETS]
        if not targets: raise ValueError('Selecione pelo menos um componente.')
        if not 1<=speed<=10: raise ValueError('Velocidade inválida.')
        # Prepare each backend independently; a missing SDK must not block fans.
        active=[]
        failures={}
        held=set()
        animated=effect not in ('Estático','Desligado')
        def fail(target, error):
            failures[target]=str(error)
            logging.error('%s: %s', target, error, exc_info=True)
        fan_targets=[t for t in targets if t in FANS]
        if fan_targets:
            try:
                self.fans.open()
                active.extend(fan_targets)
            except Exception as e:
                for t in fan_targets: fail(t,e)
        if sdk_targets:
            try:
                self.sdk.open()
            except Exception as e:
                for t in sdk_targets: fail(t,e)
            else:
                for t in sdk_targets:
                    if stop.is_set(): break
                    try:
                        self.sdk.prepare([t])
                        if self.sdk.size(t)==0: raise RuntimeError('Sem LEDs configurados no OpenRGB.')
                        active.append(t)
                    except Exception as e: fail(t,e)
        def report(sent):
            detail='; '.join(f'{t}: {e}' for t,e in failures.items())
            suffix = (' Cor fixa durante o efeito: ' + ', '.join(t for t in targets if t in held) + '.') if held else ''
            if failures:
                return f'Parcial: {sent}/{len(targets)} componentes com quadro ou cor fixa enviados. Falhas: {detail}' + suffix
            return f'Quadro enviado a {sent}/{len(targets)} componentes (confirme visualmente).' + suffix
        if not active and not stop.is_set(): raise RuntimeError(report(0))
        start=time.monotonic()
        while active and not stop.is_set():
            phase=(time.monotonic()-start)/(14-speed)
            sent=len(held)
            for t in tuple(active):
                if t in held: continue
                if stop.is_set(): break
                try:
                    if t in FANS:
                        p=FANS.index(t)+1
                        c=frame(effect if effect!='Onda' else 'Arco-íris',base,1,phase,brightness,(p-1)/3 if effect=='Onda' else 0)[0]
                        self.fans.frame(p,[c]*64)
                    else:
                        actual_effect='Estático' if animated and t in STATIC_TARGETS else effect
                        c=frame(actual_effect,base,self.sdk.size(t),phase,brightness)
                        self.sdk.frame(t,c)
                        if animated and t in STATIC_TARGETS: held.add(t)
                    sent+=1
                except Exception as e:
                    fail(t,e)
                    active.remove(t)
            notify(report(sent))
            if not active and not stop.is_set(): raise RuntimeError(report(sent))
            if not animated or all(t in held for t in active): break
            stop.wait(1.2 if fan_targets else .4)
    def close(self):
        self.fans.close(); self.sdk.close()

def validate(s):
    if not isinstance(s,dict): raise ValueError('Perfil inválido.')
    if s.get('effect') not in EFFECTS: raise ValueError('Efeito inválido.')
    parse_color(s['color'])
    if type(s.get('brightness')) is not int or not 0<=s['brightness']<=100: raise ValueError('Brilho inválido.')
    if type(s.get('speed')) is not int or not 1<=s['speed']<=10: raise ValueError('Velocidade inválida.')
    if not isinstance(s.get('targets'),list) or not s['targets'] or any(t not in ALL for t in s['targets']) or len(set(s['targets']))!=len(s['targets']): raise ValueError('Componentes inválidos.')
    return s

def run_session(settings, stop, notify):
    """Same lifetime for CLI and GUI; never reuse a stale SDK session."""
    controller = Controller()
    try:
        logging.info('Aplicando: %s', settings)
        controller.run(settings, stop, notify)
    finally:
        controller.close()


def gui_profile(s):
    """Old profiles remain readable; mouse is no longer controlled by GUI."""
    s = validate(s)
    return validate(dict(s, targets=[t for t in s['targets'] if t in GUI_TARGETS]))


def gui():
    import tkinter as tk
    from tkinter import ttk, colorchooser, filedialog, messagebox
    root=tk.Tk(); root.title('SysRGB • Linux RGB Control Center'); root.geometry('830x660'); root.minsize(710,550)
    root.configure(bg='#12141b'); style=ttk.Style(root); style.theme_use('clam')
    style.configure('.',background='#1c202a',foreground='#edf0f7',fieldbackground='#292e3b',font=('Sans',11))
    style.configure('TFrame',background='#12141b'); style.configure('TLabel',background='#12141b'); style.configure('TCheckbutton',background='#12141b'); style.configure('TButton',padding=7); style.map('TButton',background=[('active','#424a60')]); style.configure('Title.TLabel',font=('Sans',23,'bold'),foreground='#c5a6ff')
    body=ttk.Frame(root,padding=22); body.pack(fill='both',expand=True)
    ttk.Label(body,text='SysRGB',style='Title.TLabel').pack(anchor='w'); ttk.Label(body,text='Controle de iluminação • v0.1.4 experimental').pack(anchor='w',pady=(0,15))
    cols=ttk.Frame(body); cols.pack(fill='both',expand=True); cols.columnconfigure(0,weight=1); cols.columnconfigure(1,weight=1)
    left=ttk.Frame(cols); left.grid(row=0,column=0,sticky='nsew',padx=(0,12)); right=ttk.Frame(cols); right.grid(row=0,column=1,sticky='nsew')
    ttk.Label(left,text='COMPONENTES',font=('Sans',11,'bold')).pack(anchor='w',pady=(0,8))
    checks={t:tk.BooleanVar(value=True) for t in GUI_TARGETS}
    for t in GUI_TARGETS: ttk.Checkbutton(left,text=t,variable=checks[t]).pack(anchor='w',pady=4)
    def select_all(value):
        for v in checks.values(): v.set(value)
    row=ttk.Frame(left); row.pack(anchor='w',pady=8); ttk.Button(row,text='Todos',command=lambda:select_all(True)).pack(side='left'); ttk.Button(row,text='Limpar',command=lambda:select_all(False)).pack(side='left',padx=5)
    ttk.Label(left,text='Portas lógicas Lian Li: 3 / 3 / 1\nRAM: Direct • MSI: Static.\nWater cooler mantém a cor base nos efeitos.\nMouse fora do controle padrão.',wraplength=330).pack(anchor='w')
    color=tk.StringVar(value='#8000FF'); eff=tk.StringVar(value=EFFECTS[0]); bright=tk.IntVar(value=100); speed=tk.IntVar(value=5)
    swatch=tk.Canvas(right,height=58,bg='#8000FF',highlightthickness=0); swatch.pack(fill='x',pady=(0,8))
    def choose():
        c=colorchooser.askcolor(color=color.get(),parent=root)[1]
        if c: color.set(c); swatch.configure(bg=c)
    def refresh(*_):
        try: parse_color(color.get()); swatch.configure(bg='#'+color.get().lstrip('#'))
        except (ValueError,tk.TclError): pass
    color.trace_add('write',refresh)
    r=ttk.Frame(right); r.pack(fill='x'); ttk.Entry(r,textvariable=color,width=12).pack(side='left'); ttk.Button(r,text='Escolher cor',command=choose).pack(side='left',padx=6)
    ttk.Label(right,text='Efeito').pack(anchor='w',pady=(12,3)); ttk.Combobox(right,textvariable=eff,values=EFFECTS,state='readonly').pack(fill='x')
    for label,var,lo,hi in [('Intensidade relativa (%)',bright,0,100),('Velocidade do efeito',speed,1,10)]:
        ttk.Label(right,text=label).pack(anchor='w',pady=(10,0)); tk.Scale(right,from_=lo,to=hi,orient='horizontal',variable=var,bg='#12141b',fg='#edf0f7',highlightthickness=0,troughcolor='#34394b').pack(fill='x')
    events=queue.Queue(); stop=threading.Event(); worker=None; closing=False; finished=False
    status=tk.StringVar(value='Pronto. Selecione os componentes e aplique.'); ttk.Label(body,textvariable=status,wraplength=740).pack(anchor='w',pady=8)
    actions=ttk.Frame(body); actions.pack(fill='x')
    def settings(force_static=False): return validate({'targets':[t for t,v in checks.items() if v.get()],'color':color.get(),'effect':'Estático' if force_static else eff.get(),'brightness':bright.get(),'speed':speed.get()})
    def job(s):
        try: run_session(s,stop,lambda m:events.put(('info',m)))
        except Exception as e: logging.exception('Falha de controle'); events.put(('error',str(e)))
        finally: events.put(('done',''))
    def apply(force_static=False):
        nonlocal worker, finished
        if closing or (worker and worker.is_alive()): return
        try: s=settings(force_static)
        except Exception as e: messagebox.showerror('SysRGB',str(e)); return
        finished=False; stop.clear(); status.set('Enviando comandos…'); apply_btn.state(['disabled']); static_btn.state(['disabled']); stop_btn.state(['!disabled'])
        worker=threading.Thread(target=job,args=(s,)); worker.start()
    def save():
        try:
            s=settings(); p=filedialog.asksaveasfilename(defaultextension='.json',filetypes=[('Perfil JSON','*.json')]);
            if p: Path(p).write_text(json.dumps(s,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        except Exception as e: messagebox.showerror('Perfil',str(e))
    def load():
        try:
            p=filedialog.askopenfilename(filetypes=[('Perfil JSON','*.json')]);
            if not p:return
            raw=json.loads(Path(p).read_text(encoding='utf-8')); s=gui_profile(raw)
            for t,v in checks.items(): v.set(t in s['targets'])
            color.set(s['color']); eff.set(s['effect']); bright.set(s['brightness']); speed.set(s['speed']); status.set('Perfil carregado (mouse ignorado). Clique em Aplicar.' if 'Mouse Logitech' in raw['targets'] else 'Perfil carregado. Clique em Aplicar.')
        except Exception as e: messagebox.showerror('Perfil',str(e))
    apply_btn=ttk.Button(actions,text='Aplicar efeito',command=apply); apply_btn.pack(side='left')
    static_btn=ttk.Button(actions,text='Aplicar cor fixa',command=lambda:apply(True)); static_btn.pack(side='left',padx=5)
    stop_btn=ttk.Button(actions,text='Parar efeito',command=stop.set); stop_btn.pack(side='left',padx=5); stop_btn.state(['disabled'])
    ttk.Button(actions,text='Salvar perfil',command=save).pack(side='right'); ttk.Button(actions,text='Carregar perfil',command=load).pack(side='right',padx=5)
    def poll():
        nonlocal finished
        while True:
            try: kind,msg=events.get_nowait()
            except queue.Empty: break
            if kind=='error': status.set('Erro: '+msg)
            elif kind=='info': status.set(msg)
            elif kind=='done': finished=True
        if closing and not (worker and worker.is_alive()): root.destroy(); return
        if finished and not (worker and worker.is_alive()):
            finished=False
            apply_btn.state(['!disabled']); static_btn.state(['!disabled']); stop_btn.state(['disabled'])
            if stop.is_set(): status.set('Efeito parado. Última cor mantida.')
        root.after(100,poll)
    def close():
        nonlocal closing
        closing=True; stop.set(); apply_btn.state(['disabled']); static_btn.state(['disabled']); status.set('Encerrando comunicação…')
    root.protocol('WM_DELETE_WINDOW',close); poll(); root.mainloop()

def main():
    STATE.mkdir(parents=True,exist_ok=True); logging.basicConfig(filename=STATE/'sysrgb.log',level=logging.INFO,format='%(asctime)s %(levelname)s %(message)s')
    p=argparse.ArgumentParser(description='SysRGB'); p.add_argument('--diagnostico',action='store_true'); p.add_argument('--diagnostico-sdk',action='store_true',help='lista hardware pelo SDK sem aplicar cores'); p.add_argument('--cor'); p.add_argument('--componente', action='append', choices=['msi','mouse','ram1','ram2','fans'], help='seleciona um componente; pode repetir'); p.add_argument('--todos',action='store_true',help='inclui fans, RAM e MSI; mouse excluído'); p.add_argument('--efeito',choices=EFFECTS,default='Estático'); p.add_argument('--brilho',type=int,default=100); p.add_argument('--velocidade',type=int,default=5); args=p.parse_args()
    # Impede duas instâncias do SysRGB, inclusive CLI e GUI simultâneas.
    import fcntl
    with (STATE/'instance.lock').open('w') as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: p.exit(1,'SysRGB já está em execução.\n')
        if args.diagnostico_sdk:
            sdk=SDK()
            try:
                print('Iniciando detecção SDK local...', flush=True)
                inventory=sdk.inventory()
                print('Protocolo:',sdk.client.protocol_version)
                print('Dispositivos detectados:',len(inventory))
                for name,loc,n in inventory: print(f'  {name} | {loc} | {n} LEDs')
                for t in TARGETS: print(f'{t}: '+('identificado' if t in sdk.devices else 'NÃO IDENTIFICADO'))
                if not all(t in sdk.devices for t in TARGETS[:3]): raise SystemExit(2)
            except Exception as e:
                logging.exception('Diagnóstico SDK'); p.exit(1,f'Erro SDK: {e}\n')
            finally: sdk.close()
            return
        if args.diagnostico:
            import sys
            from importlib.util import find_spec
            print('Python:',sys.executable)
            print('SDK Python:', 'instalado' if find_spec('openrgb') else 'ausente — execute bash install.sh')
            print('AppImage:', (Path.home()/'Aplicativos/OpenRGB/OpenRGB.AppImage').is_file())
            print('Controladora:',find_device()); print('Portas lógicas:',PORTS); return
        if args.todos and args.componente: p.error('Use --todos ou --componente, não ambos.')
        if args.cor is None and not (args.todos or args.componente or args.efeito != 'Estático'): gui(); return
        selection={'msi':(TARGETS[2],),'mouse':(TARGETS[3],),'ram1':(TARGETS[0],),'ram2':(TARGETS[1],),'fans':FANS}
        chosen=list(dict.fromkeys(t for key in (args.componente or []) for t in selection[key])) if args.componente else list(DEFAULT_TARGETS if args.todos else FANS)
        stop=threading.Event()
        try:
            s=validate({'targets':chosen,'color':args.cor or '8000FF','effect':args.efeito,'brightness':args.brilho,'speed':args.velocidade}); run_session(s,stop,print)
        except KeyboardInterrupt: pass
if __name__=='__main__': main()
