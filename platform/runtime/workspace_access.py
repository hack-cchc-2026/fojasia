"""Issue single-use workspace links and tab sessions for the running pilot."""

from argparse import ArgumentParser
from contextlib import closing, contextmanager
from hashlib import sha256
from pathlib import Path
import re
from secrets import token_urlsafe
from sqlite3 import connect
from time import time


TOKEN_PATTERN = r"^[A-Za-z0-9_-]{43}$"
INVITE_SECONDS = 15 * 60
SESSION_SECONDS = 8 * 60 * 60
WORKSPACE_ROLES = ("gestor", "aprobador", "profesional")


def _digest(token):
    return sha256(token.encode()).digest()


class WorkspaceAccess:
    def __init__(self, state=Path("/tmp/fojasia-workspace"), *, clock=time):
        state.mkdir(mode=0o700, exist_ok=True)
        self.path = state / "access.sqlite3"
        self.clock = clock
        with self._db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS access (
                digest BLOB PRIMARY KEY, role TEXT NOT NULL, purpose TEXT NOT NULL, expires REAL NOT NULL)""")

    @contextmanager
    def _db(self):
        with closing(connect(self.path, timeout=5)) as db, db:
            yield db

    def issue(self, role):
        if role not in WORKSPACE_ROLES:
            raise ValueError("Rol de trabajo inválido")
        token = token_urlsafe(32)
        now = self.clock()
        with self._db() as db:
            db.execute("DELETE FROM access WHERE expires <= ?", (now,))
            db.execute("INSERT INTO access VALUES (?, ?, 'invite', ?)", (_digest(token), role, now + INVITE_SECONDS))
        return token

    def redeem(self, invite):
        if not re.fullmatch(TOKEN_PATTERN, invite):
            return None
        now = self.clock()
        session = token_urlsafe(32)
        with self._db() as db:
            match = db.execute("DELETE FROM access WHERE digest = ? AND purpose = 'invite' AND expires > ? RETURNING role",
                               (_digest(invite), now)).fetchone()
            if match is None:
                return None
            db.execute("INSERT INTO access VALUES (?, ?, 'session', ?)", (_digest(session), match[0], now + SESSION_SECONDS))
        return session

    def role_for(self, session):
        if not session or not re.fullmatch(TOKEN_PATTERN, session):
            return None
        with self._db() as db:
            match = db.execute("SELECT role FROM access WHERE digest = ? AND purpose = 'session' AND expires > ?",
                               (_digest(session), self.clock())).fetchone()
        return match[0] if match else None

    def revoke(self, session):
        if session and re.fullmatch(TOKEN_PATTERN, session):
            with self._db() as db:
                db.execute("DELETE FROM access WHERE digest = ? AND purpose = 'session'", (_digest(session),))


class WorkspaceIdentity:
    def __init__(self, workspace, roles, existing):
        self.workspace = workspace
        self.roles = roles
        self.existing = existing

    def authenticate(self, token):
        role = self.workspace.role_for(token)
        return self.roles[role] if role else self.existing.authenticate(token)


def main():
    parser = ArgumentParser(description="Emitir un enlace privado de acceso de un solo uso")
    parser.add_argument("role", choices=WORKSPACE_ROLES)
    args = parser.parse_args()
    invite = WorkspaceAccess().issue(args.role)
    print(f"https://fojasia.layontronic.com/#acceso/{invite}")


if __name__ == "__main__":
    main()
