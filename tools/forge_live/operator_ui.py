"""Compact Live dialog within the versioned Operator."""
import json
import time
import tkinter as tk
from tkinter import ttk
from forge_installation import read
from .operator import CLOSED_REASON,Connection, detach, peers


class LivePanel:
    def __init__(self,parent,root):
        self.window=win=tk.Toplevel(parent)
        self.root=root
        self.connection=None
        self.pair=None
        self.timer=None
        self.targets=[]
        self.deadline=None
        win.title("FORGE Operator · Live")
        win.protocol("WM_DELETE_WINDOW",self.close)
        win.resizable(False,False)
        frame=ttk.Frame(win,padding=18)
        frame.pack()
        ttk.Label(frame,text="Открытая Maya",font=("Segoe UI",15,"bold")).pack(anchor="w")
        self.target=ttk.Combobox(frame,state="readonly",width=55)
        self.target.pack(fill="x",pady=(10,5))
        self.status=tk.StringVar(value="Доступ закрыт")
        ttk.Label(frame,textvariable=self.status,wraplength=400).pack(anchor="w",pady=8)
        row=ttk.Frame(frame);row.pack(anchor="w")
        self.scan=ttk.Button(row,text="Обновить список",command=self.refresh)
        self.connect=ttk.Button(row,text="Запросить чтение",command=self.start)
        self.stop=ttk.Button(row,text="Отключить",command=self.disconnect)
        for button in (self.scan,self.connect,self.stop):button.pack(side="left",padx=(0,5))
        self.copy=ttk.Button(frame,text="Копировать профиль Codex",command=self.copy_profile)
        self.copy.pack(anchor="w",pady=(8,0))
        self.controls(False,False)
        self.refresh()

    def controls(self,connected,reading):
        self.scan.configure(state="disabled" if connected else "normal")
        self.connect.configure(state="normal" if self.targets and not connected else "disabled")
        self.stop.configure(state="normal" if connected else "disabled")
        self.copy.configure(state="normal" if reading else "disabled")
        self.target.configure(state="disabled" if connected else "readonly")

    def refresh(self):
        self.targets=[]
        try:
            pending=[p for p in (self.root/"sessions").glob("live-*") if p.is_dir() and not (p/"result.json").exists()]
            if pending:
                self.pair=pending[0].name[5:]
                self.target.set("Подключение "+self.pair[:8])
                self.status.set("Исход неизвестен. Отключите прежнее подключение для сверки с Maya.")
                self.controls(True,False)
                return
            self.targets=peers(self.root)
            labels=[f"Maya 2026.3   ·   PID {p['target']['pid']}   ·   {p['target']['epoch'][:8]}" for p in self.targets]
            self.target.configure(values=labels)
            self.target.set(labels[0] if len(labels)==1 else "")
            self.status.set("Codex · доступ закрыт" if labels else "Нет зарегистрированных совместимых Maya")
        except (OSError,ValueError,KeyError) as exc:self.status.set("HOLD · "+str(exc))
        self.controls(False,False)

    def start(self):
        index=self.target.current()
        if index<0:
            self.status.set("Выберите экземпляр Maya")
            return
        try:
            self.connection=Connection(self.root,self.targets[index]["target"]["epoch"])
            self.pair=self.connection.pair
            self.deadline=None
            self.poll()
        except (OSError,ValueError,KeyError) as exc:
            self.refresh()
            self.status.set("Запрос не подтверждён · "+str(exc))

    def poll(self):
        self.timer=None
        try:state=self.connection.heartbeat()
        except (OSError,ValueError,KeyError):state="UNKNOWN"
        self.controls(state!="CLOSED",state=="READ_ONLY")
        if state=="READ_ONLY":
            grant=self.connection.folder/"host-grant.json"
            self.deadline=read(grant)["expires_monotonic"] if grant.is_file() else None
            left=max(0,int(self.deadline-time.monotonic())) if self.deadline else 0
            self.status.set(f"Codex · только чтение · осталось {left//60}:{left%60:02d}")
        elif state=="CONFIRM_IN_MAYA":self.status.set("Подтвердите в этой Maya код "+self.pair[:8])
        elif state=="UNKNOWN":self.status.set("Связь не подтверждена. Нажмите «Отключить» для сверки.")
        else:
            closure=self.connection.folder/"host-closed.json"
            reason=CLOSED_REASON.get(read(closure)["reason"]) if closure.is_file() else None
            self.status.set("Доступ закрыт"+(" · "+reason if reason else " в Maya"))
            self.connection=self.pair=None
        if state in ("CONFIRM_IN_MAYA","READ_ONLY"):
            self.timer=self.window.after(2000,self.poll)

    def copy_profile(self):
        try:
            profile=self.connection.profile()
            self.window.clipboard_clear()
            self.window.clipboard_append("[mcp_servers.forge_live]\ncommand = "+json.dumps(profile["command"])+
                                         "\nargs = "+json.dumps(profile["args"])+"\n")
        except (ValueError,OSError):self.status.set("Профиль больше недоступен")

    def disconnect(self):
        if self.timer:self.window.after_cancel(self.timer);self.timer=None
        try:
            detach(self.root,self.pair)
            self.connection=self.pair=None
            self.status.set("Отключено · Maya продолжает работу")
            self.controls(False,False)
        except (ValueError,OSError,KeyError) as exc:
            self.status.set("Закрытие не подтверждено · "+str(exc))
            self.controls(True,False)

    def close(self):
        if not self.window.winfo_exists():return
        if self.pair:self.disconnect()
        self.window.destroy()
