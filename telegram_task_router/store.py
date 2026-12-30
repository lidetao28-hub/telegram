import sqlite3
import uuid
from contextlib import closing, contextmanager


class Store:
    def __init__(self, data):
        data.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.data = data
        self.path = data / "router.sqlite3"
        if any(
            (data / ("router.sqlite3" + suffix)).is_symlink()
            for suffix in ("", "-wal", "-shm", "-journal")
        ):
            raise ValueError("router database cannot be a link")
        with self.tx() as db:
            if db.execute("PRAGMA user_version").fetchone()[0] not in (0, 1):
                raise RuntimeError("schema not supported")
            db.execute(
                "CREATE TABLE IF NOT EXISTS task(id TEXT PRIMARY KEY,sid TEXT UNIQUE,root INTEGER NOT NULL)"
            )
            db.execute("""CREATE TABLE IF NOT EXISTS msg(
                bot INTEGER,chat INTEGER,topic TEXT,actor INTEGER,mid INTEGER,
                task TEXT NOT NULL REFERENCES task(id),direction TEXT,anchor INTEGER,
                state TEXT,aid TEXT,PRIMARY KEY(bot,chat,mid))""")
            db.execute(
                "CREATE INDEX IF NOT EXISTS task_messages ON msg(task,direction)"
            )
            db.execute("PRAGMA user_version=1")
        self.path.chmod(0o600)

    @contextmanager
    def tx(self):
        db = sqlite3.connect(self.path, timeout=0.15)
        try:
            db.execute("PRAGMA foreign_keys=ON")
            with db:
                db.execute("BEGIN IMMEDIATE")
                yield db
        finally:
            db.close()

    @staticmethod
    def _parent(db, q):
        row = db.execute(
            "SELECT task FROM msg WHERE bot=? AND chat=? AND topic=? AND actor=? AND mid=?",
            (*q.scope, q.parent),
        ).fetchone()
        return row[0] if row else None

    def lookup_parent(self, q):
        # Read-only preflight before the host hook. Recheck under the write lock in claim.
        with closing(
            sqlite3.connect(self.path.as_uri() + "?mode=ro", uri=True, timeout=0.15)
        ) as db:
            return self._parent(db, q)

    def claim(self, q):
        with self.tx() as db:
            if db.execute(
                "SELECT 1 FROM msg WHERE bot=? AND chat=? AND mid=?",
                (q.bot, q.chat, q.mid),
            ).fetchone():
                return None
            task = self._parent(db, q)
            if q.expected_task is not None and task != q.expected_task:
                return None
            if task is None:
                task = uuid.uuid4().hex
                db.execute("INSERT INTO task(id,root) VALUES(?,?)", (task, q.mid))
            db.execute(
                "INSERT INTO msg VALUES(?,?,?,?,?,?,'in',?,'queued',NULL)",
                (*q.scope, q.mid, task, q.parent),
            )
            return task

    def sid(self, t):
        with self.tx() as db:
            return db.execute("SELECT sid FROM task WHERE id=?", (t,)).fetchone()[0]

    def pin(self, t, sid):
        with self.tx() as db:
            if (
                db.execute(
                    "UPDATE task SET sid=? WHERE id=? AND (sid IS NULL OR sid=?)",
                    (sid, t, sid),
                ).rowcount
                != 1
            ):
                raise RuntimeError("cannot move session")

    def mark(self, q, state, aid=None):
        with self.tx() as db:
            n = db.execute(
                "UPDATE msg SET state=?,aid=coalesce(?,aid) WHERE bot=? AND chat=? AND mid=? AND direction='in'",
                (state, aid, q.bot, q.chat, q.mid),
            ).rowcount
            if n != 1:
                raise RuntimeError("missing question")

    def fail(self, q):
        """Fence ambiguous work and say whether a failure notice is safe."""
        with self.tx() as db:
            args = (q.bot, q.chat, q.mid)
            row = db.execute(
                "SELECT state FROM msg WHERE bot=? AND chat=? AND mid=? AND direction='in'",
                args,
            ).fetchone()
            if not row or row[0] not in ("queued", "starting", "submitted", "sending"):
                return False
            sending = row[0] == "sending"
            db.execute(
                "UPDATE msg SET state=? WHERE bot=? AND chat=? AND mid=? AND direction='in'",
                ("delivery_unknown" if sending else "uncertain", *args),
            )
            return not sending

    def sent(self, q, t, mid):
        with self.tx() as db:
            db.execute(
                "INSERT INTO msg VALUES(?,?,?,?,?,?,'out',?,'sent',NULL)",
                (*q.scope, mid, t, q.mid),
            )

    def legacy_proof(self, task):
        with self.tx() as db:
            row = db.execute(
                "SELECT t.root,m.aid FROM task t JOIN msg m ON t.id=m.task AND t.root=m.mid WHERE t.id=? AND m.direction='in' AND m.state='done'",
                (task,),
            ).fetchone()
            if not row or not row[1]:
                raise RuntimeError("missing prior admission")
            return row

    def legacy_turns(self, task):
        with self.tx() as db:
            return {
                (aid, f"ttr-{task}-{mid}")
                for aid, mid in db.execute(
                    "SELECT aid,mid FROM msg WHERE task=? AND direction='in' "
                    "AND state='done' AND aid IS NOT NULL",
                    (task,),
                )
            }

    def unsettled(self, task, q):
        """An earlier unconfirmed turn may still be executing after connection loss."""
        with self.tx() as db:
            return (
                db.execute(
                    """SELECT 1 FROM msg WHERE task=? AND direction='in'
                    AND state IN ('starting','submitted','uncertain','sending','delivery_unknown','queued')
                    AND rowid < (SELECT rowid FROM msg WHERE bot=? AND chat=? AND mid=?) LIMIT 1""",
                    (task, q.bot, q.chat, q.mid),
                ).fetchone()
                is not None
            )
