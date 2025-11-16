"""bank_store.py

Provides a BankStore class that implements account balances and transaction
history. Supports in-memory and SQLite-backed stores (file path).

This module is used by the gRPC server but is also independently testable.
"""

import sqlite3
import threading
import uuid
from datetime import datetime
from typing import Optional, List, Dict


class InsufficientFunds(Exception):
    pass


class NotFound(Exception):
    pass


class BankStore:
    def __init__(self, db_path: Optional[str] = None):
        self._lock = threading.Lock()
        self.db_path = db_path
        if db_path:
            self._init_db()
        else:
            # in-memory
            self.accounts = {
                "alice": 1000.0,
                "bob": 500.0,
                "carol": 20.0,
            }
            self.transactions = []

    def _init_db(self):
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        cur = self.conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS accounts (
                user_id TEXT PRIMARY KEY,
                balance REAL NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS transactions (
                transaction_id TEXT PRIMARY KEY,
                from_user_id TEXT,
                to_user_id TEXT,
                amount REAL,
                timestamp TEXT,
                remark TEXT
            )
            """
        )
        # seed default accounts if empty
        cur.execute("SELECT COUNT(*) FROM accounts")
        if cur.fetchone()[0] == 0:
            cur.executemany(
                "INSERT INTO accounts(user_id, balance) VALUES(?,?)",
                [("alice", 1000.0), ("bob", 500.0), ("carol", 20.0)],
            )
        self.conn.commit()

    def get_balance(self, user_id: str) -> float:
        if self.db_path:
            cur = self.conn.cursor()
            cur.execute("SELECT balance FROM accounts WHERE user_id=?", (user_id,))
            row = cur.fetchone()
            if not row:
                raise NotFound(user_id)
            return float(row[0])
        else:
            if user_id not in self.accounts:
                raise NotFound(user_id)
            return self.accounts[user_id]

    def update_balance(self, user_id: str, delta: float) -> float:
        with self._lock:
            if self.db_path:
                cur = self.conn.cursor()
                cur.execute("SELECT balance FROM accounts WHERE user_id=?", (user_id,))
                row = cur.fetchone()
                if not row:
                    raise NotFound(user_id)
                new_bal = float(row[0]) + delta
                if new_bal < 0:
                    raise InsufficientFunds()
                cur.execute("UPDATE accounts SET balance=? WHERE user_id=?", (new_bal, user_id))
                self.conn.commit()
                return new_bal
            else:
                if user_id not in self.accounts:
                    raise NotFound(user_id)
                new_bal = self.accounts[user_id] + delta
                if new_bal < 0:
                    raise InsufficientFunds()
                self.accounts[user_id] = new_bal
                return new_bal

    def initiate_transfer(self, from_user: str, to_user: str, amount: float, remark: str = "") -> Dict:
        if amount <= 0:
            raise ValueError("amount must be positive")
        with self._lock:
            # check existence and funds
            if self.db_path:
                cur = self.conn.cursor()
                cur.execute("SELECT balance FROM accounts WHERE user_id=?", (from_user,))
                row = cur.fetchone()
                if not row:
                    raise NotFound(from_user)
                from_bal = float(row[0])
                cur.execute("SELECT balance FROM accounts WHERE user_id=?", (to_user,))
                row2 = cur.fetchone()
                if not row2:
                    raise NotFound(to_user)
                if from_bal < amount:
                    raise InsufficientFunds()
                new_from = from_bal - amount
                new_to = float(row2[0]) + amount
                cur.execute("UPDATE accounts SET balance=? WHERE user_id=?", (new_from, from_user))
                cur.execute("UPDATE accounts SET balance=? WHERE user_id=?", (new_to, to_user))
                tx_id = str(uuid.uuid4())
                ts = datetime.utcnow().isoformat()
                cur.execute(
                    "INSERT INTO transactions(transaction_id, from_user_id, to_user_id, amount, timestamp, remark) VALUES(?,?,?,?,?,?)",
                    (tx_id, from_user, to_user, amount, ts, remark),
                )
                self.conn.commit()
                return {"transaction_id": tx_id, "timestamp": ts}
            else:
                if from_user not in self.accounts:
                    raise NotFound(from_user)
                if to_user not in self.accounts:
                    raise NotFound(to_user)
                if self.accounts[from_user] < amount:
                    raise InsufficientFunds()
                self.accounts[from_user] -= amount
                self.accounts[to_user] += amount
                tx_id = str(uuid.uuid4())
                ts = datetime.utcnow()
                rec = {
                    "transaction_id": tx_id,
                    "from_user_id": from_user,
                    "to_user_id": to_user,
                    "amount": amount,
                    "timestamp": ts,
                    "remark": remark,
                }
                self.transactions.append(rec)
                return {"transaction_id": tx_id, "timestamp": ts}

    def get_history(self, user_id: str) -> List[Dict]:
        if self.db_path:
            cur = self.conn.cursor()
            cur.execute(
                "SELECT transaction_id, from_user_id, to_user_id, amount, timestamp, remark FROM transactions WHERE from_user_id=? OR to_user_id=? ORDER BY timestamp",
                (user_id, user_id),
            )
            rows = cur.fetchall()
            out = []
            for r in rows:
                out.append({
                    "transaction_id": r[0],
                    "from_user_id": r[1],
                    "to_user_id": r[2],
                    "amount": r[3],
                    "timestamp": r[4],
                    "remark": r[5],
                })
            return out
        else:
            out = []
            for r in self.transactions:
                if r["from_user_id"] == user_id or r["to_user_id"] == user_id:
                    out.append(r)
            return out
