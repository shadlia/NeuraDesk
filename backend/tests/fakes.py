"""An in-memory stand-in for Supabase, shared by the tests that go through HTTP."""

from types import SimpleNamespace


class FakeQuery:
    """The small part of the Supabase query builder the repositories use."""

    def __init__(self, db, table):
        self.db, self.table = db, table
        self.filters = []
        self.max_rows = None
        self.order_column = None
        self.newest_first = False
        self.action = "select"
        self.payload = None

    # ── what to do ───────────────────────────────────────────────────
    def select(self, _columns):
        return self

    def insert(self, row):
        self.action, self.payload = "insert", row
        return self

    def update(self, changes):
        self.action, self.payload = "update", changes
        return self

    def delete(self):
        self.action = "delete"
        return self

    # ── which rows ───────────────────────────────────────────────────
    def eq(self, column, value):
        self.filters.append(lambda r: r[column] == value)
        return self

    def in_(self, column, values):
        self.filters.append(lambda r: r[column] in values)
        return self

    def order(self, column, desc=False):
        self.order_column, self.newest_first = column, desc
        return self

    def limit(self, n):
        self.max_rows = n
        return self

    def execute(self):
        self.db.queries += 1
        rows = self.db.tables.setdefault(self.table, [])

        if self.action == "insert":
            new_row = self.db.fill_defaults(self.table, dict(self.payload))
            rows.append(new_row)
            return SimpleNamespace(data=[new_row])

        matching = [r for r in rows if all(f(r) for f in self.filters)]
        if self.action == "update":
            for r in matching:
                r.update(self.payload)
        elif self.action == "delete":
            self.db.tables[self.table] = [r for r in rows if r not in matching]
        elif self.order_column:
            matching.sort(key=lambda r: r[self.order_column], reverse=self.newest_first)
        return SimpleNamespace(data=matching[: self.max_rows])


class FakeSupabase:
    """
    ``tables`` maps a table name to its rows (plain dicts, as Supabase returns them).
    ``tokens`` maps a login token to the user id it belongs to.
    """

    def __init__(self, tables, tokens):
        self.tables = tables
        self.tokens = tokens
        self.queries = 0
        self.auth = SimpleNamespace(get_user=self._get_user)

    def table(self, name):
        return FakeQuery(self, name)

    def fill_defaults(self, table, row):
        """Add the columns the real database fills in on insert."""
        now = "2026-12-20T12:00:00+00:00"
        row.setdefault("id", f"{table}-{len(self.tables[table]) + 1}")
        row.setdefault("created_at", now)
        if table == "conversations":
            row.setdefault("updated_at", now)
            row.setdefault("is_favorite", False)
            row.setdefault("is_archived", False)
        return row

    def _get_user(self, jwt):
        if jwt not in self.tokens:
            raise ValueError("invalid JWT")  # the real client raises on a bad token too
        return SimpleNamespace(user=SimpleNamespace(id=self.tokens[jwt]))
