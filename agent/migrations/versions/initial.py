from alembic import op

revision = "001"
down_revision = None


def upgrade():
    op.execute(
        "CREATE TABLE pets (name TEXT PRIMARY KEY, history TEXT NOT NULL, vaccination TEXT NOT NULL)"
    )
    op.execute("CREATE TABLE slots (id INTEGER PRIMARY KEY, at TEXT NOT NULL UNIQUE)")
    op.execute("""CREATE TABLE visits (
        id INTEGER PRIMARY KEY, pet TEXT NOT NULL REFERENCES pets(name),
        kind TEXT NOT NULL, slot INTEGER NOT NULL UNIQUE REFERENCES slots(id),
        version INTEGER NOT NULL DEFAULT 1)""")
    op.execute("""INSERT INTO pets VALUES
        ('Kassandra','Check-in on Dec 1','Record signed Nov 2'),
        ('Milo','Check-in on Dec 2','Record signed Nov 3'),
        ('Cleo','New patient','No records on file'),
        ('Nina','New patient','No records on file')""")
    op.execute("""INSERT INTO slots VALUES
        (1,'2026-12-15T20:00:00+00:00'),(2,'2026-12-18T10:00:00+00:00'),
        (3,'2026-12-21T08:00:00+00:00'),(4,'2026-12-21T14:00:00+00:00')""")
    op.execute(
        "INSERT INTO visits(id,pet,kind,slot) VALUES (101,'Kassandra','Follow-up',1),(102,'Milo','Vaccination',2)"
    )


def downgrade():
    for table in ("visits", "slots", "pets"):
        op.drop_table(table)
