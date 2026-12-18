"""Client-scoped, inclusive as-of views over the demo schema."""
from datetime import date
from pathlib import Path
import sqlite3


def open_readonly(path):
    path = Path(path)
    if not path.is_file():
        raise ValueError("Database missing. Create it with the init command.")
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)


class Evidence:
    def __init__(self, db, client, as_of):
        if date.fromisoformat(as_of).isoformat() != as_of:
            raise ValueError("Use YYYY-MM-DD")
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only = ON")
        self.db = db
        self.params = {"client": client, "cutoff": as_of}
        if not self.brief():
            raise ValueError("Unknown client or brief unavailable at cutoff")

    def _rows(self, sql):
        return [dict(row) for row in self.db.execute(sql, self.params)]

    def brief(self):
        rows = self._rows("SELECT * FROM clients WHERE client=:client AND available<=:cutoff")
        return rows[0] if rows else None

    def limits(self):
        capacity = {}
        if self._available("fulfillment"):
            capacity = {r["ad"]: r["max_orders"] for r in self._rows("""
                SELECT f.* FROM fulfillment f JOIN ads USING(ad) WHERE client=:client""")}
        rows = self._rows("""
            SELECT a.ad,a.market,a.ceiling AS ad_cap,m.ceiling AS market_cap
            FROM ads a LEFT JOIN markets m USING(client,market)
            WHERE a.client=:client ORDER BY a.ad""")

        return [dict(r, max_orders=capacity.get(r["ad"])) for r in rows]

    def creatives(self):
        return self._rows("""
            SELECT c.* FROM creatives c JOIN ads a USING(ad)
            WHERE a.client=:client AND c.published=(
                SELECT MAX(published) FROM creatives WHERE ad=c.ad AND published<=:cutoff)
            ORDER BY c.ad""")

    def _available(self, table):
        return self.db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
        ).fetchone() is not None

    def policies(self):
        if not self._available("policies"):
            return []
        return self._rows("""
            SELECT p.* FROM policies p JOIN ads a USING(ad)
            WHERE a.client=:client AND p.version<=:cutoff ORDER BY p.version,p.ad""")

    def reviews(self):
        if not self._available("reviews"):
            return []
        return self._rows("""
            SELECT r.* FROM reviews r JOIN ads a USING(ad)
            WHERE a.client=:client AND r.version<=:cutoff AND r.published<=:cutoff
            ORDER BY r.id""")

    def performance(self):
        return self._rows("""
            SELECT r.* FROM reports r JOIN ads a USING(ad)
            WHERE a.client=:client AND r.day<=:cutoff AND r.published=(
                SELECT MAX(published) FROM reports
                WHERE ad=r.ad AND day=r.day AND published<=:cutoff)
            ORDER BY r.ad,r.day""")

    def experiments(self):
        return self._rows("""
            SELECT e.* FROM experiments e JOIN ads a ON a.ad=e.control
            JOIN ads b ON b.ad=e.treatment AND a.client=b.client
            WHERE a.client=:client AND e.published=(
                SELECT MAX(published) FROM experiments WHERE id=e.id AND published<=:cutoff)
            ORDER BY e.id""")
