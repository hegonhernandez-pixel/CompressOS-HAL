"""Single-worker, persistent local render queue."""
from contextlib import closing, contextmanager
import fcntl
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys


class Queue:
    def __init__(self, database):
        self.database = Path(database).resolve()
        with closing(sqlite3.connect(self.database)) as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS jobs (
                    id INTEGER PRIMARY KEY, fingerprint TEXT NOT NULL, args TEXT NOT NULL,
                    priority INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'queued',
                    attempts INTEGER NOT NULL DEFAULT 0, error TEXT
                )
            """)
            connection.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS active_fingerprint ON jobs(fingerprint)
                WHERE status IN ('queued', 'running')
            """)
            connection.commit()

    @contextmanager
    def transaction(self):
        with closing(sqlite3.connect(self.database)) as connection:
            connection.row_factory = sqlite3.Row
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                yield connection

    def enqueue(self, arguments, priority=0):
        serialized = json.dumps(arguments)
        fingerprint = hashlib.sha256(serialized.encode()).hexdigest()
        with self.transaction() as connection:
            connection.execute(
                "INSERT OR IGNORE INTO jobs(fingerprint, args, priority) VALUES (?, ?, ?)",
                (fingerprint, serialized, priority),
            )
            job = connection.execute(
                "SELECT id FROM jobs WHERE fingerprint = ? AND status IN ('queued', 'running')",
                (fingerprint,),
            ).fetchone()
            return job["id"]

    def list(self, *, include_arguments=False):
        with self.transaction() as connection:
            columns = "id, status, priority, attempts, error"
            if include_arguments:
                columns += ", args"
            return [dict(row) for row in connection.execute(f"SELECT {columns} FROM jobs ORDER BY id")]

    def cancel_pending(self, job_id):
        with self.transaction() as connection:
            return connection.execute(
                "UPDATE jobs SET status = 'cancelled' WHERE id = ? AND status = 'queued'", (job_id,)
            ).rowcount == 1

    def run(self):
        with self.database.with_suffix(self.database.suffix + ".worker.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.transaction() as connection:
                connection.execute("""
                    UPDATE jobs SET status = CASE WHEN attempts < 2 THEN 'queued' ELSE 'failed' END,
                    error = 'Worker interrumpido' WHERE status = 'running'
                """)
            while True:
                with self.transaction() as connection:
                    job = connection.execute("""
                        SELECT id, args FROM jobs WHERE status = 'queued'
                        ORDER BY priority DESC, id LIMIT 1
                    """).fetchone()
                    if job is None:
                        return
                    connection.execute("""
                        UPDATE jobs SET status = 'running', attempts = attempts + 1 WHERE id = ?
                    """, (job["id"],))
                result = subprocess.run(
                    [sys.executable, "-m", "studio", *json.loads(job["args"])],
                    stderr=subprocess.PIPE, text=True, pass_fds=(lock.fileno(),),
                )
                status = "done" if result.returncode == 0 else "failed"
                with self.transaction() as connection:
                    connection.execute("UPDATE jobs SET status = ?, error = ? WHERE id = ?",
                                       (status, result.stderr[-4000:] or None, job["id"]))


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Cola local de render")
    parser.add_argument("database", type=Path)
    actions = parser.add_subparsers(dest="action", required=True)
    add = actions.add_parser("add")
    add.add_argument("--priority", type=int, default=0)
    add.add_argument("project", type=Path)
    add.add_argument("output", type=Path)
    add.add_argument("--codec", choices=("av1", "vp9"), default="av1")
    for name in ("width", "height", "fps"):
        add.add_argument(f"--{name}", type=int, required=True)
    actions.add_parser("list")
    actions.add_parser("run")
    cancel = actions.add_parser("cancel")
    cancel.add_argument("job", type=int)
    options = parser.parse_args()
    queue = Queue(options.database)
    try:
        if options.action == "add":
            print(queue.enqueue([
                str(options.project.resolve()), str(options.output.absolute()), "--codec", options.codec,
                "--width", str(options.width), "--height", str(options.height), "--fps", str(options.fps),
            ], options.priority))
        elif options.action == "list":
            print(json.dumps(queue.list(), ensure_ascii=False, indent=2))
        elif options.action == "cancel":
            if not queue.cancel_pending(options.job):
                parser.exit(1, "El trabajo debe estar en espera para cancelarlo desde este comando\n")
        else:
            queue.run()
    except BlockingIOError:
        parser.exit(1, "La cola ya tiene un worker activo\n")


if __name__ == "__main__":
    main()
