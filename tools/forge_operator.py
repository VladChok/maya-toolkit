"""Installed desktop operator for the existing FORGE session backend."""
import json
from pathlib import Path
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from forge_installation import PROFILE,check,identity,permanent_kind,plain,read,session_dir
from forge_p02_session import view

NAMES={'codex':'Codex','claude':'Claude Code','t3':'T3 CLI','local':'Локальная модель'}
STATES={'DISCONNECTED':'Доступ закрыт','READ_ONLY':'Только чтение','STARTING':'Запускается',
        'STOPPING':'Останавливается','CLOSED':'Завершена','RECOVERED':'Восстановлена','HOLD':'Требуется проверка'}
BG='#f4f5f2'; INK='#192c2b'; MUTED='#4e6260'; ACCENT='#00675d'; PAPER='#ffffff'; LINE='#d4ddda'


def overview(root,state):
    marker=identity(root)
    sessions=[]
    for p in (root/'sessions').iterdir():
        if not p.is_dir():continue
        if p.name.startswith('live-'):
            continue
        try:
            folder=session_dir(root,p.name)
            meta=read(folder/'session.json')
            check(meta['id']==p.name and meta['layout']==marker['id'],'WRONG_SESSION')
            item=view(folder)
            sessions.append(dict(id=p.name,created=p.stat().st_ctime,**item))
        except (KeyError,ValueError,OSError,RuntimeError) as exc:
            sessions.append(dict(id=p.name,state='HOLD',created=0,reason=str(exc)))
    previous=state['history'][-1]['previous'] if state['history'] else None
    settings=root/'settings/private-stage.json'
    live_busy=any(p.is_dir() and not (p/'result.json').is_file() for p in (root/'sessions').glob('live-*'))
    return dict(version=state['active']['version'],profile=PROFILE,live_busy=live_busy,sessions=sorted(sessions,key=lambda s:-s['created']),
                previous=previous and previous['version'],stage=read(settings)['path'] if settings.is_file() else None)


def execute(root,*args,setup=False):
    program='forge_pilot_setup.py' if setup else 'forge_installation.py'
    command=[str(Path(sys.executable).with_name('python.exe')),'-I','-B','-X','utf8',str(root/program),'--root',str(root),*args]
    run=subprocess.run(command,capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW,timeout=180)
    try: result=json.loads(run.stdout)
    except ValueError: raise RuntimeError('Ответ FORGE не получен. Откройте журналы сессии.') from None
    if run.returncode:raise RuntimeError(result.get('reason','HOLD'))
    return result


class Operator:
    def __init__(self,window,root):
        self.w,self.root=window,root
        self.events=queue.Queue();self.busy=False;self.polling=False;self.pending=None
        self.closed=False;self.data={};self.sid=None;self.keylist=[];self.timer=None
        window.title('FORGE — управление подключениями')
        window.geometry('868x555');window.minsize(840,540);window.configure(bg=BG)
        window.protocol('WM_DELETE_WINDOW',self.close)
        window.option_add('*Font',('Segoe UI',10))
        style=ttk.Style(window);style.theme_use('clam')
        style.configure('TButton',padding=(10,7),foreground=INK,background='#e8edea',borderwidth=0)
        style.map('TButton',foreground=[('disabled','#788683')],background=[('active','#d5e4df')])
        style.configure('Accent.TButton',background=ACCENT,foreground='white')
        style.map('Accent.TButton',foreground=[('disabled','#76827f'),('!disabled','white')],
                  background=[('disabled','#dfe6e2'),('active','#00574f')])
        style.configure('TCombobox',padding=5,fieldbackground=PAPER)
        header=tk.Frame(window,bg=INK,padx=22,pady=13);header.pack(fill='x')
        tk.Label(header,text='FORGE',font=('Segoe UI',21,'bold'),bg=INK,fg='white').pack(side='left')
        tk.Label(header,text='Управление подключениями',bg=INK,fg='#c3d9cf',padx=17).pack(side='left')
        self.version=tk.StringVar(value='Пилот');tk.Label(header,textvariable=self.version,bg=INK,fg='#bddbd0').pack(side='right')
        body=tk.Frame(window,bg=BG,padx=16,pady=14);body.pack(fill='both',expand=True)
        body.columnconfigure(1,weight=1);body.rowconfigure(0,weight=1)
        sidebar=tk.Frame(body,bg=BG,width=230);sidebar.grid(row=0,column=0,sticky='nsw',padx=(0,16))
        self.label(sidebar,'Тестовые сессии',font=('Segoe UI',13,'bold')).pack(anchor='w',pady=(0,8))
        self.sessions=tk.Listbox(sidebar,width=30,height=8,activestyle='none',selectmode='browse',exportselection=False,
            bg=PAPER,fg=INK,highlightbackground=LINE,highlightthickness=1,bd=0,selectbackground='#d2ebe2',selectforeground=INK)
        self.sessions.pack(fill='both',expand=True);self.sessions.bind('<<ListboxSelect>>',self.select)
        self.btn={}
        self.button(sidebar,'start','Новая тестовая Maya',self.start).pack(fill='x',pady=(10,4))
        self.button(sidebar,'live','Live · открытая Maya',self.open_live).pack(fill='x')
        if permanent_kind(root)=='PERMANENT_E':self.btn['live'].state(['disabled'])
        self.live_panel=None
        card=tk.Frame(body,bg=PAPER,padx=19,pady=14,highlightbackground=LINE,highlightthickness=1)
        card.grid(row=0,column=1,sticky='nsew');card.columnconfigure(0,weight=1)
        self.state=self.value(card,'Состояние сессии',0,('Segoe UI',18,'bold'),ACCENT)
        self.target=self.value(card,'UUID сессии',2,('Consolas',10),INK)
        self.detail=tk.StringVar();self.label(card,variable=self.detail,bg=PAPER,fg=MUTED).grid(row=4,column=0,sticky='w',pady=(0,9))
        ttk.Separator(card).grid(row=5,column=0,sticky='ew',pady=4)
        self.label(card,'Клиент',bg=PAPER,fg=MUTED).grid(row=6,column=0,sticky='w',pady=(5,3))
        row=tk.Frame(card,bg=PAPER);row.grid(row=7,column=0,sticky='ew')
        self.client=tk.StringVar(value='Codex')
        self.combo=ttk.Combobox(row,state='readonly',textvariable=self.client,values=list(NAMES.values()),width=17)
        self.combo.pack(side='left',padx=(0,8))
        self.button(row,'grant','Разрешить чтение',lambda:self.action('grant-read',client=True),accent=True).pack(side='left')
        self.lease=tk.StringVar();self.label(card,variable=self.lease,bg=PAPER,fg=MUTED).grid(row=8,column=0,sticky='w',pady=(6,8))
        actions=tk.Frame(card,bg=PAPER);actions.grid(row=9,column=0,sticky='w')
        self.button(actions,'config','Копировать конфигурацию',self.copy_config).pack(side='left',padx=(0,7))
        self.button(actions,'revoke','Отозвать',lambda:self.action('revoke')).pack(side='left')
        ttk.Separator(card).grid(row=10,column=0,sticky='ew',pady=10)
        bottom=tk.Frame(card,bg=PAPER);bottom.grid(row=11,column=0,sticky='w')
        self.button(bottom,'logs','Журналы',self.logs).pack(side='left')
        self.button(bottom,'recover','Восстановление',lambda:self.action('recover')).pack(side='left',padx=7)
        self.button(bottom,'stop','Остановить Maya',self.stop).pack(side='left')
        footer=tk.Frame(window,bg=BG,padx=16);footer.pack(fill='x',pady=(0,9))
        self.note=tk.StringVar(value='Чтение установленной версии…')
        self.label(footer,variable=self.note,wrap=510).pack(side='left',fill='x',expand=True,anchor='w')
        self.button(footer,'preflight','Проверить',self.preflight).pack(side='left',padx=(0,5))
        self.button(footer,'update','Обновить',self.update).pack(side='left',padx=(0,5))
        self.button(footer,'rollback','Откатить',self.rollback).pack(side='left')
        self.next_poll=0;self.draw();self.tick()

    def label(self,parent,text='',*,variable=None,bg=BG,fg=INK,font=('Segoe UI',10),wrap=0):
        return tk.Label(parent,text=text,textvariable=variable,bg=bg,fg=fg,font=font,anchor='w',justify='left',wraplength=wrap)

    def value(self,parent,title,row,font,color):
        self.label(parent,title,bg=PAPER,fg=MUTED).grid(row=row,column=0,sticky='w')
        var=tk.StringVar();self.label(parent,variable=var,bg=PAPER,font=font,fg=color).grid(row=row+1,column=0,sticky='w',pady=(0,6))
        return var

    def button(self,parent,key,title,fn,accent=False):
        self.btn[key]=ttk.Button(parent,text=title,command=fn,style='Accent.TButton' if accent else 'TButton')
        return self.btn[key]

    def close(self):
        if self.live_panel:self.live_panel.close()
        self.closed=True
        if self.timer is not None:self.w.after_cancel(self.timer)
        self.w.destroy()

    def open_live(self):
        from forge_live.operator_ui import LivePanel
        if self.live_panel and self.live_panel.window.winfo_exists():
            self.live_panel.window.lift()
        else:self.live_panel=LivePanel(self.w,self.root)

    def task(self,fn,done=None,*,poll=False):
        if self.busy:
            if self.polling and not poll and self.pending is None:self.pending=(fn,done)
            return
        self.busy=True
        self.polling=poll
        if not poll:self.draw();self.note.set('Выполняется…')
        def run():
            try:self.events.put((done,fn(),None,poll))
            except Exception as exc:self.events.put((done,None,str(exc),poll))
        threading.Thread(target=run,daemon=True).start()

    def tick(self):
        try: done,result,err,poll=self.events.get_nowait()
        except queue.Empty:pass
        else:
            self.busy=False;self.polling=False
            if err:
                self.note.set('HOLD · '+err)
                if poll:self.data={};self.render()
                else:messagebox.showerror('FORGE · HOLD',err,parent=self.w)
            elif done:done(result)
            elif not poll:self.note.set('Результат: '+result.get('state','Готово'))
            self.next_poll=time.monotonic()+(2 if poll else 0)
            if self.pending and not self.closed:
                fn,callback=self.pending;self.pending=None;self.task(fn,callback)
        if not self.closed:
            self.draw()
            if not self.busy and time.monotonic()>=self.next_poll:
                self.task(lambda:execute(self.root,'overview'),self.received,poll=True)
            self.timer=self.w.after(300,self.tick)

    def received(self,result):
        first=not self.data
        self.data=result
        if first:self.note.set('Профиль  '+result['profile'])
        self.render()

    def render(self):
        rows=self.data.get('sessions',[])
        self.keylist=[s['id'] for s in rows]
        if self.sid not in self.keylist:self.sid=self.keylist[0] if len(rows)==1 else None
        self.sessions.delete(0,'end')
        for s in rows:
            self.sessions.insert('end','  '+s['id'][:8]+'   '+STATES.get(s['state'],s['state']))
        if self.sid in self.keylist:self.sessions.selection_set(self.keylist.index(self.sid))
        self.draw()

    def select(self,_event=None):
        chosen=self.sessions.curselection()
        if chosen:self.sid=self.keylist[chosen[0]];self.draw()

    def draw(self):
        rows=self.data.get('sessions',[]);sel=next((s for s in rows if s['id']==self.sid),{})
        state=sel.get('state');idle=not self.data.get('live_busy') and all(s['state'] in ('CLOSED','RECOVERED') for s in rows)
        self.version.set('Пилот   /   '+self.data.get('version','…'))
        reason=sel.get('reason') or sel.get('details',{}).get('reason') or sel.get('launch',{}).get('reason')
        self.state.set(STATES.get(state,'Выберите сессию' if rows else 'Нет открытых сессий'))
        self.target.set(self.sid or '—')
        self.detail.set(('PID '+str(sel.get('host',{}).get('pid') or sel.get('launch',{}).get('owned_pid') or '—'))+
                        '     ·     Maya 2026.3     ·     одноразовая сцена')
        remaining=max(0,int(sel.get('expires_at',0)-time.time()))
        if state=='READ_ONLY' and not remaining:self.state.set('Срок истёк')
        reading=state=='READ_ONLY' and remaining>0
        if state=='READ_ONLY':self.client.set(NAMES.get(sel.get('client'),'Codex'))
        self.combo.configure(state='disabled' if state=='READ_ONLY' else 'readonly')
        self.lease.set(('До отзыва   %02d:%02d'%(remaining//60,remaining%60)) if reading else
                       ('HOLD · '+str(reason)[:62] if state=='HOLD' else 'Разрешение действует 10 минут.' if state=='DISCONNECTED' else 'Разрешение отсутствует'))
        flags=dict(start=idle,grant=state=='DISCONNECTED',config=reading,revoke=state=='READ_ONLY',logs=bool(sel),
                   recover=state in ('HOLD','CLOSED'),stop=state in ('READ_ONLY','DISCONNECTED'),update=idle,
                   rollback=idle and bool(self.data.get('previous')),preflight=True)
        for k,enable in flags.items():
            ready=not self.busy or (self.polling and self.pending is None)
            self.btn[k].state(['!disabled'] if self.data and enable and ready else ['disabled'])

    def active_client(self):
        return next(k for k,v in NAMES.items() if v==self.client.get())

    def action(self,verb,client=False,done=None):
        if not self.sid:return
        args=[verb,'--session',self.sid,*(['--client',self.active_client()] if client else [])]
        self.task(lambda:execute(self.root,*args),done)

    def start(self):
        stage=self.data.get('stage')
        if not stage or not Path(stage).is_dir():
            stage=filedialog.askdirectory(title='Приватная копия Maya для одноразовых сцен',parent=self.w)
        if not stage:return
        def started(result):self.sid=result['session'];self.note.set('Запуск тестовой Maya…')
        self.task(lambda:execute(self.root,'start','--stage',stage),started)

    def stop(self):
        if messagebox.askyesno('Остановить тестовую Maya?',self.sid or '',parent=self.w):self.action('stop')

    def copy_config(self):
        def copy(value):
            text=value['text'] if 'text' in value else json.dumps(value['config'],ensure_ascii=False,indent=2)
            self.w.clipboard_clear();self.w.clipboard_append(text);self.note.set('Конфигурация скопирована')
        self.action('config',client=True,done=copy)

    def logs(self):
        def opened(paths):
            dlg=tk.Toplevel(self.w);dlg.title('Журналы FORGE');dlg.geometry('720x420')
            tabs=ttk.Notebook(dlg);tabs.pack(fill='both',expand=True)
            for key,title in [('controller','Контроллер'),('processes','Процессы'),('host','Maya'),('receipts','Квитанции')]:
                box=tk.Text(tabs,wrap='word',font=('Consolas',9))
                p=plain(Path(paths[key]))
                content='Записей пока нет'
                if p.is_file():
                    with p.open('rb') as fp:
                        fp.seek(max(0,p.stat().st_size-12000));content=fp.read().decode('utf8','replace')
                box.insert('end',content);box.configure(state='disabled');box.see('end');tabs.add(box,text=title)
            self.note.set('Открыты журналы выбранной сессии')
        self.action('logs',done=opened)

    def preflight(self):
        client=self.active_client()
        self.task(lambda:execute(self.root,'preflight','--client',client),
                  lambda _:self.note.set(NAMES[client]+' · контрольные суммы проверены'))

    def update(self):
        kit=filedialog.askopenfilename(title='Комплект FORGE',filetypes=[('FORGE ZIP','*.zip')],parent=self.w)
        if not kit:return
        pin=simpledialog.askstring('Проверка комплекта','Опубликованный SHA-256 комплекта',parent=self.w)
        if not pin:return
        flags=[]
        if permanent_kind(self.root):
            if not messagebox.askyesno('Обновление пилота','Новый комплект принят FRIDAY и одобрен владельцем?',parent=self.w):return
            flags=['--owner-and-friday-approved']
        self.task(lambda:execute(self.root,'install','--kit',kit,'--sha256',pin.strip(),*flags,setup=True),self.changed)

    def changed(self,_result):
        self.note.set('Версия переключена. Откройте панель заново.')
        messagebox.showinfo('Версия переключена','Откройте FORGE Operator снова.',parent=self.w);self.close()

    def rollback(self):
        if messagebox.askyesno('Откатить выпуск?','Вернуться к версии '+str(self.data.get('previous'))+'?',parent=self.w):
            self.task(lambda:execute(self.root,'rollback'),self.changed)


def show(root):
    window=tk.Tk();Operator(window,root);window.mainloop()
