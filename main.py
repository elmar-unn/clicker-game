"""
Clicker+ Desktop rakendus

Tehnoloogia:
- GUI: CustomTkinter
- Andmebaas: SQLite (fail database.db)

Funktsioonid:
- Kasutaja registreerimine ja sisselogimine
- Clicker mäng
- Shop (click power ja auto-clicker)
- Progressi salvestamine
- Score salvestamine leaderboardi
- Top 10 leaderboard
"""

import sqlite3
import secrets
import hashlib
from datetime import datetime

import customtkinter as ctk
from tkinter import messagebox

DB_FILE = "database.db"


# ------------------------------------------------
# ANDMEBAASI FUNKTSIOONID
# ------------------------------------------------

def db_conn():
    """Avab SQLite ühenduse."""
    conn = sqlite3.connect(DB_FILE)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Loob vajalikud tabelid kui neid ei eksisteeri."""
    conn = db_conn()
    cur = conn.cursor()

    # kasutajad
    cur.execute("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        salt TEXT,
        pw_hash TEXT,
        created_at TEXT
    )
    """)

    # kasutaja mängu progress
    cur.execute("""
    CREATE TABLE IF NOT EXISTS progress(
        username TEXT PRIMARY KEY,
        score INTEGER,
        click_power INTEGER,
        autoclickers REAL,
        updated_at TEXT
    )
    """)

    # leaderboard
    cur.execute("""
    CREATE TABLE IF NOT EXISTS scores(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT,
        score INTEGER,
        created_at TEXT
    )
    """)

    conn.commit()
    conn.close()


# ------------------------------------------------
# PAROOLI HASHIMINE
# ------------------------------------------------

def hash_password(password, salt_hex):
    """Loob PBKDF2 hash paroolist."""
    salt = bytes.fromhex(salt_hex)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 120000)
    return dk.hex()


def create_user(username, password):
    """Loob uue kasutaja."""
    salt = secrets.token_hex(16)
    pw_hash = hash_password(password, salt)

    conn = db_conn()

    try:
        conn.execute(
            "INSERT INTO users(username,salt,pw_hash,created_at) VALUES (?,?,?,?)",
            (username, salt, pw_hash, datetime.now().isoformat())
        )

        conn.execute(
            "INSERT INTO progress(username,score,click_power,autoclickers,updated_at) VALUES (?,?,?, ?,?)",
            (username, 0, 1, 0, datetime.now().isoformat())
        )

        conn.commit()
        return True

    except sqlite3.IntegrityError:
        return False

    finally:
        conn.close()


def verify_user(username, password):
    """Kontrollib kas parool klapib."""
    conn = db_conn()

    row = conn.execute(
        "SELECT salt,pw_hash FROM users WHERE username=?",
        (username,)
    ).fetchone()

    conn.close()

    if not row:
        return False

    salt, stored = row
    return hash_password(password, salt) == stored


# ------------------------------------------------
# PROGRESS
# ------------------------------------------------

def load_progress(username):
    conn = db_conn()

    row = conn.execute(
        "SELECT score,click_power,autoclickers FROM progress WHERE username=?",
        (username,)
    ).fetchone()

    conn.close()

    if not row:
        return (0, 1, 0)

    return row


def save_progress(username, score, click_power, autoclickers):
    conn = db_conn()

    conn.execute("""
    UPDATE progress
    SET score=?, click_power=?, autoclickers=?, updated_at=?
    WHERE username=?
    """, (
        score,
        click_power,
        autoclickers,
        datetime.now().isoformat(),
        username
    ))

    conn.commit()
    conn.close()


# ------------------------------------------------
# LEADERBOARD
# ------------------------------------------------

def save_score(username, score):
    conn = db_conn()

    conn.execute(
        "INSERT INTO scores(username,score,created_at) VALUES (?,?,?)",
        (username, score, datetime.now().isoformat())
    )

    conn.commit()
    conn.close()


def get_top10():
    conn = db_conn()

    rows = conn.execute("""
    SELECT username,score
    FROM scores
    ORDER BY score DESC
    LIMIT 10
    """).fetchall()

    conn.close()

    return rows


# ------------------------------------------------
# GUI
# ------------------------------------------------

ctk.set_appearance_mode("dark")


class App(ctk.CTk):

    def __init__(self):

        super().__init__()

        self.title("Clicker+")
        self.geometry("1000x600")

        self.username = None
        self.score = 0
        self.click_power = 1
        self.autoclickers = 0

        self.show_login()


    # ------------------------------------------------
    # LOGIN SCREEN
    # ------------------------------------------------

    def show_login(self):

        for w in self.winfo_children():
            w.destroy()

        frame = ctk.CTkFrame(self)
        frame.pack(pady=100)

        ctk.CTkLabel(frame, text="Login / Register", font=("Arial", 24)).pack(pady=10)

        self.user_entry = ctk.CTkEntry(frame, placeholder_text="Username")
        self.user_entry.pack(pady=5)

        self.pass_entry = ctk.CTkEntry(frame, placeholder_text="Password", show="*")
        self.pass_entry.pack(pady=5)

        ctk.CTkButton(frame, text="Register", command=self.register).pack(pady=5)
        ctk.CTkButton(frame, text="Login", command=self.login).pack(pady=5)


    def register(self):

        u = self.user_entry.get()
        p = self.pass_entry.get()

        if create_user(u, p):
            messagebox.showinfo("OK", "Kasutaja loodud")
        else:
            messagebox.showerror("Error", "Username juba olemas")


    def login(self):

        u = self.user_entry.get()
        p = self.pass_entry.get()

        if verify_user(u, p):

            self.username = u
            self.score, self.click_power, self.autoclickers = load_progress(u)

            self.show_game()

        else:
            messagebox.showerror("Error", "Vale login")


    # ------------------------------------------------
    # GAME SCREEN
    # ------------------------------------------------

    def show_game(self):

        for w in self.winfo_children():
            w.destroy()

        top = ctk.CTkLabel(self, text=f"Kasutaja: {self.username}")
        top.pack()

        self.score_label = ctk.CTkLabel(self, text=f"Score: {self.score}", font=("Arial", 24))
        self.score_label.pack(pady=20)

        click_btn = ctk.CTkButton(self, text="CLICK", height=80, command=self.click)
        click_btn.pack(pady=10)

        ctk.CTkButton(self, text="Save progress", command=self.save_prog).pack(pady=5)
        ctk.CTkButton(self, text="Save score", command=self.save_score_btn).pack(pady=5)

        ctk.CTkLabel(self, text="Leaderboard").pack(pady=10)

        self.lb = ctk.CTkTextbox(self, height=200)
        self.lb.pack()

        self.refresh_lb()

        self.autoclick_loop()


    # ------------------------------------------------
    # MÄNGULOOGIKA
    # ------------------------------------------------

    def click(self):

        self.score += self.click_power
        self.score_label.configure(text=f"Score: {self.score}")


    def save_prog(self):

        save_progress(self.username, self.score, self.click_power, self.autoclickers)
        messagebox.showinfo("OK", "Progress salvestatud")


    def save_score_btn(self):

        save_score(self.username, self.score)
        self.refresh_lb()


    def refresh_lb(self):

        self.lb.delete("0.0", "end")

        for i, (u, s) in enumerate(get_top10(), start=1):
            self.lb.insert("end", f"{i}. {u} - {s}\n")


    def autoclick_loop(self):

        if self.autoclickers > 0:
            self.score += self.autoclickers
            self.score_label.configure(text=f"Score: {self.score}")

        self.after(1000, self.autoclick_loop)


# ------------------------------------------------
# PROGRAMMI START
# ------------------------------------------------

init_db()

app = App()
app.mainloop()