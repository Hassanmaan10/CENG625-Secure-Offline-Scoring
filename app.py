"""Offline robotics scoring desktop interface."""

from __future__ import annotations

import argparse
import re
import sqlite3
import tkinter as tk
from pathlib import Path
from tkinter import ttk, filedialog, messagebox

from scoring import (
    ScoringError, ScoreStore, create_card, fingerprint, generate_desk_keys,
    generate_judge_keys,
)

BG, WHITE, NAVY = "#F3F6F8", "#FFFFFF", "#152B3B"
TEXT, MUTED, LINE = "#243C4B", "#536B78", "#DCE5E9"
ACCENT, HOVER = "#076D68", "#055952"
DEFAULT_DATABASE = Path(__file__).resolve().parent / "data" / "scoring.db"
PEM = [("PEM key", "*.pem"), ("All files", "*.*")]
CARDS = [("Signed scorecard", "*.json"), ("All files", "*.*")]
ERRORS = (ScoringError, OSError, ValueError, sqlite3.Error)


class ScrollPane(ttk.Frame):
    """Keep all controls accessible even on a smaller display."""

    def __init__(self, parent):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, bg=BG, highlightthickness=0)
        self.canvas.pack(side="left", fill="both", expand=True)
        ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview).pack(side="right", fill="y")
        # The scrollbar is the second packed widget.
        self.canvas.configure(yscrollcommand=self.winfo_children()[-1].set)
        self.body = ttk.Frame(self.canvas, padding=10)
        self.window = self.canvas.create_window((0, 0), window=self.body, anchor="nw")
        self.canvas.bind("<Configure>", self._resize)
        self.body.bind("<Configure>", self._resize)

    def _resize(self, _=None):
        width = max(1, self.canvas.winfo_width())
        height = max(self.canvas.winfo_height(), self.body.winfo_reqheight())
        self.canvas.itemconfigure(self.window, width=width, height=height)
        self.canvas.configure(scrollregion=(0, 0, width, height))


class ScoringApp:
    def __init__(self, root: tk.Tk, database: Path):
        self.root = root
        self.database = database.resolve()
        self.store = ScoreStore(self.database)

        # Key paths and passphrases are held only while the application is open.
        for name in ("judge_private", "judge_public", "judge_password", "desk_private",
                     "desk_public", "desk_password", "recipient", "new_judge_id",
                     "new_judge_public", "assigned_judge", "selected_card", "filter_event",
                     "filter_team"):
            setattr(self, name, tk.StringVar())
        for name in ("judge_fp", "desk_fp", "recipient_fp", "registration_fp"):
            setattr(self, name, tk.StringVar(value="No public key selected"))
        self.recipient_confirmed = tk.BooleanVar(value=False)
        self.total_text = tk.StringVar(value="0 points")
        self.count_text = tk.StringVar(value="0 accepted runs")
        self._style()
        self._build()
        self.refresh_judges()
        self.refresh_assignments()
        self.refresh_scores()

    def _style(self):
        # Tk may inherit very large physical-pixel scaling on high-DPI Windows.
        # Cap the point-to-pixel ratio to keep the entire workflow readable in this window.
        scaling=float(self.root.tk.call("tk", "scaling"))
        self.root.tk.call("tk", "scaling", min(scaling, 1.4))
        self.root.title("Secure Offline Scoring | Robotics Competitions")
        self.root.configure(bg=BG)
        self.root.geometry(f"1200x{min(925, max(680, self.root.winfo_screenheight()-100))}")
        self.root.minsize(960, 660)
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(".", font=("Segoe UI", 10), foreground=TEXT)
        style.configure("TFrame", background=BG)
        style.configure("Card.TFrame", background=WHITE)
        style.configure("TLabel", background=BG, foreground=TEXT)
        style.configure("Card.TLabel", background=WHITE, foreground=TEXT)
        style.configure("Help.TLabel", background=WHITE, foreground=MUTED, font=("Segoe UI", 9))
        style.configure("Title.TLabel", background=BG, foreground=NAVY, font=("Segoe UI", 24, "bold"))
        style.configure("Section.TLabel", background=WHITE, foreground=NAVY, font=("Segoe UI", 15, "bold"))
        style.configure("Metric.TLabel", background=WHITE, foreground=ACCENT, font=("Segoe UI", 26, "bold"))
        style.configure("Fingerprint.TLabel", background=WHITE, foreground=ACCENT, font=("Consolas", 9))
        style.configure("TButton", background=WHITE, foreground=NAVY, bordercolor=LINE, padding=(11, 7))
        style.map("TButton", background=[("active", "#E5F1EF"), ("pressed", "#DCE9E8")])
        style.configure("Accent.TButton", background=ACCENT, foreground=WHITE, bordercolor=ACCENT,
                        lightcolor=ACCENT, darkcolor=ACCENT, font=("Segoe UI", 10, "bold"), padding=(12, 9))
        style.map("Accent.TButton", background=[("active", HOVER), ("pressed", HOVER)])
        style.configure("TEntry", fieldbackground=WHITE, bordercolor=LINE, padding=6)
        style.configure("TCombobox", fieldbackground=WHITE, bordercolor=LINE, padding=5)
        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab", background="#E7EDF0", foreground=MUTED,
                        font=("Segoe UI", 11, "bold"), padding=(15, 8), borderwidth=0)
        style.map("TNotebook.Tab", background=[("selected", WHITE)], foreground=[("selected", ACCENT)])
        style.configure("Card.TCheckbutton", background=WHITE, foreground=TEXT)
        style.map("Card.TCheckbutton", background=[("active", WHITE)])
        style.configure("Treeview", background=WHITE, fieldbackground=WHITE, foreground=TEXT,
                        bordercolor=LINE, rowheight=28, font=("Segoe UI", 10))
        style.map("Treeview", background=[("selected", "#CDEAE7")], foreground=[("selected", NAVY)])
        style.configure("Treeview.Heading", background="#EAF1F2", foreground=NAVY, font=("Segoe UI", 10, "bold"))

    def _build(self):
        shell = ttk.Frame(self.root, padding=(22, 15))
        shell.pack(fill="both", expand=True)
        header = ttk.Frame(shell)
        header.pack(fill="x", pady=(0, 12))
        left = ttk.Frame(header)
        left.pack(side="left")
        ttk.Label(left, text="Secure Offline Scoring", style="Title.TLabel").pack(anchor="w")
        ttk.Label(left, text="Confidential scorecards for robotics competitions",
                  foreground=MUTED).pack(anchor="w", pady=(3, 0))
        ttk.Label(header, text="OFFLINE  /  NO NETWORK REQUIRED", foreground=ACCENT,
                  font=("Segoe UI", 10, "bold")).pack(side="right", anchor="ne", pady=12)
        self.tabs = ttk.Notebook(shell)
        self.tabs.pack(fill="both", expand=True)
        judge = ScrollPane(self.tabs)
        desk = ttk.Frame(self.tabs, padding=8)
        self.tabs.add(judge, text="  Judge workspace  ")
        self.tabs.add(desk, text="  Scoring desk  ")
        self._build_judge(judge.body)
        self._build_desk(desk)
        ttk.Label(shell, text=f"Local SQLite database: {self.database.name}", foreground=MUTED,
                  font=("Segoe UI", 9)).pack(anchor="w", pady=(8, 0))

    @staticmethod
    def _columns(parent):
        parent.columnconfigure(0, weight=1, uniform="cols")
        parent.columnconfigure(1, weight=1, uniform="cols")
        parent.rowconfigure(0, weight=1)

    def _card(self, parent, col, title, description):
        card = ttk.Frame(parent, style="Card.TFrame", padding=16)
        card.grid(row=0, column=col, sticky="nsew", padx=((0, 7) if col == 0 else (7, 0)))
        card.columnconfigure(0, weight=1)
        ttk.Label(card,text=title,style="Section.TLabel").grid(row=0,column=0,sticky="w")
        ttk.Label(card,text=description,style="Help.TLabel",wraplength=470).grid(
            row=1,column=0,sticky="ew",pady=(5,9))
        return card

    def _field(self, parent, row, label, variable=None, *, secret=False, browse=None):
        if variable is None:
            variable = tk.StringVar()
        ttk.Label(parent,text=label,style="Card.TLabel").grid(row=row,column=0,sticky="w",pady=(6,3))
        line = ttk.Frame(parent,style="Card.TFrame")
        line.grid(row=row+1,column=0,sticky="ew")
        line.columnconfigure(0,weight=1)
        entry=ttk.Entry(line,textvariable=variable,show="*" if secret else "",font=("Segoe UI",10))
        entry.grid(row=0,column=0,sticky="ew")
        if browse:
            ttk.Button(line,text="Browse...",command=browse).grid(row=0,column=1,padx=(6,0))
            variable.trace_add("write",lambda *_:entry.after_idle(lambda:entry.xview_moveto(1)))
        return variable

    def _button(self,parent,row,text,command,accent=False):
        ttk.Button(parent,text=text,command=command,
                   style="Accent.TButton" if accent else "TButton").grid(
            row=row,column=0,sticky="ew",pady=(9,0))

    def _fp_row(self,parent,row,variable):
        frame=ttk.Frame(parent,style="Card.TFrame")
        frame.grid(row=row,column=0,sticky="ew",pady=(5,4))
        frame.columnconfigure(0,weight=1)
        ttk.Label(frame,text="SHA-256 fingerprint",style="Help.TLabel").grid(row=0,column=0,sticky="w")
        ttk.Label(frame,textvariable=variable,style="Fingerprint.TLabel",wraplength=390).grid(
            row=1,column=0,columnspan=2,sticky="ew",pady=(3,0))
        ttk.Button(frame,text="Copy",command=lambda:self._copy(variable.get())).grid(row=0,column=1)

    def _status(self,parent,row):
        label=tk.Label(parent,text="Ready",font=("Segoe UI",10),anchor="w",justify="left",
                       background="#EEF4F5",foreground=MUTED,padx=10,pady=9,wraplength=470)
        label.grid(row=row,column=0,sticky="ew",pady=(9,0))
        return label

    @staticmethod
    def status(label,message,kind="info"):
        palette={"info":("#EEF4F5",MUTED),"success":("#E6F4EB","#17653B"),
                 "warning":("#FFF3DE","#975A11"),"error":("#FCE9E9","#AB3439")}
        bg,fg=palette[kind]
        label.configure(text=message,background=bg,foreground=fg)

    def _copy(self,value):
        if len(value)==95 and ":" in value:
            self.root.clipboard_clear()
            self.root.clipboard_append(value)
        else:
            self.root.bell()

    def _choose(self, var, title, types=PEM):
        selected=filedialog.askopenfilename(parent=self.root,title=title,filetypes=types)
        if selected:
            var.set(selected)

    def _display_fp(self, source, target):
        try:
            if source.get().strip():
                target.set(fingerprint(source.get()))
            else:
                target.set("No public key selected")
        except ERRORS:
            target.set("Invalid or unreadable public key")

    def _recipient_changed(self,*_):
        self.recipient_confirmed.set(False)
        self._display_fp(self.recipient,self.recipient_fp)

    def _keypair(self,role,private_var,public_var,password,fp_var,status_label):
        if not password.get().strip():
            self.status(status_label,"Enter a passphrase before generating the key pair.","error")
            return
        folder=filedialog.askdirectory(parent=self.root,title=f"Choose a folder for the {role} keys")
        if not folder:
            return
        private_path=Path(folder)/f"{role}-private.pem"
        public_path=Path(folder)/f"{role}-public.pem"
        if private_path.exists() or public_path.exists():
            self.status(status_label,"Keys already exist. Choose another folder or load the existing files.","error")
            return
        try:
            generate=generate_judge_keys if role=="judge" else generate_desk_keys
            generate(private_path,public_path,password.get())
            private_var.set(str(private_path))
            public_var.set(str(public_path))
            fp_var.set(fingerprint(public_path))
            self.status(status_label,f"Keys saved. Share only {public_path.name}; keep the private key secret.","success")
        except ERRORS as exc:
            self.status(status_label,str(exc),"error")

    def _build_judge(self,parent):
        self._columns(parent)
        keys=self._card(parent,0,"1. Prepare keys","Generate a signing identity once or load existing keys.")
        score=self._card(parent,1,"2. Export scorecard","Enter the assigned run and export the signed, encrypted file.")
        self._field(keys,2,"Judge private key (PEM)",self.judge_private,
                    browse=lambda:self._choose(self.judge_private,"Choose judge private key"))
        self._field(keys,4,"Judge public key (PEM)",self.judge_public,
                    browse=lambda:self._choose(self.judge_public,"Choose judge public key"))
        self._field(keys,6,"Private-key passphrase",self.judge_password,secret=True)
        self._button(keys,8,"Generate Ed25519 key pair...",
                     lambda:self._keypair("judge",self.judge_private,self.judge_public,
                                           self.judge_password,self.judge_fp,self.judge_status))
        self._fp_row(keys,9,self.judge_fp)
        self.judge_status=self._status(keys,10)
        self.judge_public.trace_add("write",lambda *_:self._display_fp(self.judge_public,self.judge_fp))
        ttk.Separator(keys).grid(row=11,column=0,sticky="ew",pady=10)
        self._field(keys,12,"Recipient desk public key (PEM)",self.recipient,
                    browse=lambda:self._choose(self.recipient,"Choose scoring desk public key"))
        self._fp_row(keys,14,self.recipient_fp)
        ttk.Checkbutton(keys,text="I compared the recipient fingerprint in person.",
                        variable=self.recipient_confirmed,style="Card.TCheckbutton").grid(
            row=15,column=0,sticky="w",pady=(3,0))
        self.recipient.trace_add("write",self._recipient_changed)
        self.judge_id=self._field(score,2,"Judge ID")
        self.event=self._field(score,4,"Event ID")
        self.team=self._field(score,6,"Team ID")
        self.run=self._field(score,8,"Run ID")
        self.points=self._field(score,10,"Points (whole number, 0-100)")
        self._button(score,12,"Encrypt, sign & save scorecard...",self._export,True)
        self.export_status=self._status(score,13)
        ttk.Label(score,text="The scorecard can be transferred by USB. Do not transfer private keys.",
                  style="Help.TLabel",wraplength=470).grid(row=14,column=0,sticky="ew",pady=(12,0))

    def _export(self):
        try:
            if not self.recipient_confirmed.get():
                raise ScoringError("Compare and confirm the recipient fingerprint first.")
            if not self.judge_private.get() or not self.recipient.get() or not self.judge_password.get():
                raise ScoringError("Select both key files and enter the judge private-key passphrase.")
            raw=self.points.get().strip()
            if not raw.isdigit() or not 0<=int(raw)<=100:
                raise ScoringError("Points must be a whole number from 0 to 100.")
            values=[v.get().strip() for v in (self.judge_id,self.event,self.team,self.run)]
            if any(not value for value in values):
                raise ScoringError("Enter judge, event, team, and run IDs.")
            basename=re.sub(r"[^a-zA-Z0-9_.-]","_","_".join(values[1:]))[:100]
            destination=filedialog.asksaveasfilename(
                parent=self.root,title="Save encrypted and signed scorecard",defaultextension=".json",
                filetypes=CARDS,initialfile=f"{basename}.score.json")
            if not destination:
                return
            path=create_card(*values,int(raw),self.judge_private.get(),self.judge_password.get(),
                             self.recipient.get(),destination)
            self.status(self.export_status,f"Scorecard secured and saved: {Path(path).name}","success")
        except ERRORS as exc:
            self.status(self.export_status,str(exc),"error")

    def _build_desk(self,parent):
        self.desk_tabs=ttk.Notebook(parent)
        self.desk_tabs.pack(fill="both",expand=True)
        for title,builder in [
            ("1. Keys & judges",self._build_setup),
            ("2. Assign runs",self._build_assign),
            ("3. Import & scores",self._build_import),
            ("4. Review conflicts",self._build_conflicts),
        ]:
            pane=ScrollPane(self.desk_tabs)
            self.desk_tabs.add(pane,text=title)
            builder(pane.body)

    def _tree(self,parent,row,columns,labels,widths,height=5):
        container=ttk.Frame(parent,style="Card.TFrame")
        container.grid(row=row,column=0,sticky="nsew",pady=(7,0))
        container.columnconfigure(0,weight=1)
        container.rowconfigure(0,weight=1)
        parent.rowconfigure(row,weight=1)
        tree=ttk.Treeview(container,columns=columns,show="headings",height=height,selectmode="browse")
        tree.grid(row=0,column=0,sticky="nsew")
        for name,label,width in zip(columns,labels,widths):
            tree.heading(name,text=label)
            tree.column(name,width=width,minwidth=65,stretch=True)
        ybar=ttk.Scrollbar(container,orient="vertical",command=tree.yview)
        ybar.grid(row=0,column=1,sticky="ns")
        xbar=ttk.Scrollbar(container,orient="horizontal",command=tree.xview)
        xbar.grid(row=1,column=0,sticky="ew")
        tree.configure(yscrollcommand=ybar.set,xscrollcommand=xbar.set)
        return tree

    @staticmethod
    def _replace(tree,rows,keys):
        if tree.get_children():
            tree.delete(*tree.get_children())
        for row in rows:
            tree.insert("","end",values=tuple(row[key] for key in keys))

    def _build_setup(self,parent):
        self._columns(parent)
        keys=self._card(parent,0,"Desk key pair","The desk private key unwraps scorecard keys. Share the public key with judges.")
        register=self._card(parent,1,"Register judges","Compare each judge's fingerprint before recording the public key.")
        self._field(keys,2,"Desk private key (PEM)",self.desk_private,
                    browse=lambda:self._choose(self.desk_private,"Choose desk private key"))
        self._field(keys,4,"Desk public key (PEM)",self.desk_public,
                    browse=lambda:self._choose(self.desk_public,"Choose desk public key"))
        self._field(keys,6,"Private-key passphrase",self.desk_password,secret=True)
        self._button(keys,8,"Generate RSA-3072 key pair...",
                     lambda:self._keypair("desk",self.desk_private,self.desk_public,
                                           self.desk_password,self.desk_fp,self.desk_key_status))
        self._fp_row(keys,9,self.desk_fp)
        self.desk_key_status=self._status(keys,10)
        self.desk_public.trace_add("write",lambda *_:self._display_fp(self.desk_public,self.desk_fp))
        self._field(register,2,"Judge ID",self.new_judge_id)
        self._field(register,4,"Judge public key (PEM)",self.new_judge_public,
                    browse=lambda:self._choose(self.new_judge_public,"Choose judge public key"))
        self._fp_row(register,6,self.registration_fp)
        self.new_judge_public.trace_add("write",lambda *_:self._display_fp(self.new_judge_public,self.registration_fp))
        self._button(register,7,"Verify fingerprint & register judge",self._register,True)
        self.registration_status=self._status(register,8)
        ttk.Label(register,text="Registered judges",style="Card.TLabel",
                  font=("Segoe UI",10,"bold")).grid(row=9,column=0,sticky="w",pady=(10,0))
        self.judges_tree=self._tree(register,10,("judge_id","fingerprint"),
                                     ("Judge ID","Fingerprint"),(120,650),height=3)

    def _register(self):
        try:
            judge=self.new_judge_id.get().strip()
            path=self.new_judge_public.get().strip()
            if not judge or not path:
                raise ScoringError("Enter the judge ID and select the public key.")
            digest=fingerprint(path)
            if not messagebox.askyesno("Confirm judge identity",
                f"Judge: {judge}\n\nSHA-256 fingerprint:\n{digest}\n\n"
                "Does the fingerprint match the judge's key when compared in person?",parent=self.root):
                return
            self.store.register_judge(judge,path)
            self.refresh_judges()
            self.status(self.registration_status,f"{judge} registered successfully.","success")
        except ERRORS as exc:
            self.status(self.registration_status,str(exc),"error")

    def refresh_judges(self):
        rows=self.store.list_judges()
        self._replace(self.judges_tree,rows,("judge_id","fingerprint"))
        ids=[row["judge_id"] for row in rows]
        self.judge_choice.configure(values=ids)
        if self.assigned_judge.get() not in ids:
            self.assigned_judge.set(ids[0] if ids else "")

    def _build_assign(self,parent):
        self._columns(parent)
        form=self._card(parent,0,"Assign a run","Assign every event, team and run to one registered judge.")
        listing=self._card(parent,1,"Assigned runs","Only the assigned judge can submit a score for the run.")
        self.assign_event=self._field(form,2,"Event ID")
        self.assign_team=self._field(form,4,"Team ID")
        self.assign_run=self._field(form,6,"Run ID")
        ttk.Label(form,text="Registered judge",style="Card.TLabel").grid(row=8,column=0,sticky="w",pady=(6,3))
        self.judge_choice=ttk.Combobox(form,textvariable=self.assigned_judge,state="readonly",font=("Segoe UI",10))
        self.judge_choice.grid(row=9,column=0,sticky="ew")
        self._button(form,10,"Save assignment",self._assign,True)
        self.assignment_status=self._status(form,11)
        self.assignments_tree=self._tree(listing,2,("event","team","run","judge_id"),
                                          ("Event","Team","Run","Judge"),(110,110,70,120),height=10)
        self._button(listing,3,"Refresh assignments",self.refresh_assignments)

    def _assign(self):
        try:
            values=[v.get().strip() for v in (self.assign_event,self.assign_team,self.assign_run,self.assigned_judge)]
            if any(not field for field in values):
                raise ScoringError("Enter all run fields and select a registered judge.")
            self.store.assign(*values)
            self.refresh_assignments()
            self.status(self.assignment_status,f"Assigned {values[0]} / {values[1]} / {values[2]} to {values[3]}.","success")
        except ERRORS as exc:
            self.status(self.assignment_status,str(exc),"error")

    def refresh_assignments(self):
        self._replace(self.assignments_tree,self.store.list_assignments(),("event","team","run","judge_id"))

    def _build_import(self,parent):
        self._columns(parent)
        importing=self._card(parent,0,"Import scorecard","Verify the signature, decrypt, validate the assigned run, and prevent double counting.")
        scores=self._card(parent,1,"Accepted scores","Only accepted original scores contribute to the displayed total.")
        self._field(importing,2,"Desk private key (PEM)",self.desk_private,
                    browse=lambda:self._choose(self.desk_private,"Choose desk private key"))
        self._field(importing,4,"Private-key passphrase",self.desk_password,secret=True)
        self._field(importing,6,"Encrypted scorecard (JSON)",self.selected_card,
                    browse=lambda:self._choose(self.selected_card,"Choose signed scorecard",CARDS))
        self._button(importing,8,"Verify & import",self._import,True)
        self.import_status=self._status(importing,9)
        ttk.Label(importing,text="A repeated score is ignored. A different score for the same run is saved for review without replacing the original.",
                  style="Help.TLabel",wraplength=470).grid(row=10,column=0,sticky="ew",pady=(12,0))
        metric=ttk.Frame(scores,style="Card.TFrame")
        metric.grid(row=2,column=0,sticky="ew")
        ttk.Label(metric,textvariable=self.total_text,style="Metric.TLabel").pack(side="left")
        ttk.Label(metric,textvariable=self.count_text,style="Help.TLabel").pack(side="right",anchor="s",pady=8)
        filters=ttk.Frame(scores,style="Card.TFrame")
        filters.grid(row=3,column=0,sticky="ew",pady=(8,0))
        filters.columnconfigure(0,weight=1)
        filters.columnconfigure(1,weight=1)
        ttk.Label(filters,text="Event filter (optional)",style="Help.TLabel").grid(row=0,column=0,sticky="w")
        ttk.Label(filters,text="Team filter (optional)",style="Help.TLabel").grid(row=0,column=1,sticky="w")
        ttk.Entry(filters,textvariable=self.filter_event,font=("Segoe UI",10)).grid(row=1,column=0,sticky="ew",padx=(0,4))
        ttk.Entry(filters,textvariable=self.filter_team,font=("Segoe UI",10)).grid(row=1,column=1,sticky="ew",padx=(4,0))
        actions=ttk.Frame(scores,style="Card.TFrame")
        actions.grid(row=4,column=0,sticky="e",pady=(5,0))
        ttk.Button(actions,text="Clear",command=self._clear_filters).pack(side="left",padx=4)
        ttk.Button(actions,text="Apply filters / refresh",command=self.refresh_scores).pack(side="left")
        self.scores_tree=self._tree(scores,5,("event","team","run","judge_id","points"),
                                     ("Event","Team","Run","Judge","Points"),(105,100,65,95,70),height=8)

    def _import(self):
        try:
            if not all((self.selected_card.get(),self.desk_private.get(),self.desk_password.get())):
                raise ScoringError("Choose the scorecard and desk private key, then enter the passphrase.")
            result=self.store.import_card(self.selected_card.get(),self.desk_private.get(),self.desk_password.get())
            if result.status=="accepted":
                outcome=f"ACCEPTED - {result.score} points recorded."
                kind="success"
            elif result.status=="duplicate":
                outcome=f"DUPLICATE - {result.score} points already recorded; total unchanged."
                kind="warning"
            else:
                outcome=(f"REVIEW REQUIRED - submitted {result.submitted_score} points; "
                         f"original {result.score} points kept. Total unchanged.")
                kind="warning"
            self.status(self.import_status,outcome,kind)
            self.refresh_scores()
        except ERRORS as exc:
            self.status(self.import_status,f"REJECTED - {exc}","error")

    def _clear_filters(self):
        self.filter_event.set("")
        self.filter_team.set("")
        self.refresh_scores()

    def refresh_scores(self):
        event=self.filter_event.get().strip() or None
        team=self.filter_team.get().strip() or None
        rows=[score for score in self.store.list_scores()
              if (event is None or score["event"]==event) and (team is None or score["team"]==team)]
        self._replace(self.scores_tree,rows,("event","team","run","judge_id","points"))
        self.total_text.set(f"{sum(row['points'] for row in rows)} points")
        self.count_text.set(f"{len(rows)} accepted run{'s' if len(rows)!=1 else ''}")
        self.refresh_conflicts()

    def _build_conflicts(self,parent):
        parent.columnconfigure(0,weight=1)
        parent.rowconfigure(0,weight=1)
        review=self._card(parent,0,"Conflicting scores",
                          "A valid but different submission for an existing run needs organizer review. The accepted original remains unchanged.")
        columns=("event","team","run","judge_id","original_points","submitted_points","received_at")
        self.conflicts_tree=self._tree(review,2,columns,
            ("Event","Team","Run","Judge","Original","Submitted","Received UTC"),
            (130,120,75,120,80,85,190),height=12)
        self._button(review,3,"Refresh review records",self.refresh_conflicts)

    def refresh_conflicts(self):
        self._replace(self.conflicts_tree,self.store.list_conflicts(),
                      ("event","team","run","judge_id","original_points","submitted_points","received_at"))


def main():
    parser=argparse.ArgumentParser(description="Secure Offline Scoring for Robotics Competitions")
    parser.add_argument("--database",type=Path,default=DEFAULT_DATABASE,help="SQLite database path")
    parser.add_argument("--check-ui",action="store_true",help="Construct and validate the UI without entering the event loop")
    args=parser.parse_args()
    args.database.parent.mkdir(parents=True,exist_ok=True)
    root=tk.Tk()
    if args.check_ui:
        root.withdraw()
    try:
        ScoringApp(root,args.database)
        if args.check_ui:
            root.update_idletasks()
            print("Tkinter UI constructed successfully.")
            root.destroy()
        else:
            root.mainloop()
    except ERRORS as exc:
        if args.check_ui:
            raise
        messagebox.showerror("Unable to open scoring database",str(exc),parent=root)
        root.destroy()


if __name__=="__main__":
    main()



