"""Names for the interactive demo. All appointments and records are fictional."""

from datetime import date

from sqlalchemy import text

from .clinic import NOW, Clinic

# Only relative ages supplied by the owner are known.
CATS = {
    "Kassandra": ("Kassandra Helenna", date.fromisoformat("2020-08-22")),
    "Milo": ("Kleber Maurício", date.fromisoformat("2016-04-10")),
    "Cleo": ("Geremmyas Eduardo", date.fromisoformat("2020-08-22")),
    "Nina": ("Olga", date.fromisoformat("2024-12-20")),
}


def details(birth):
    today = NOW.date()
    years = (
        today.year - birth.year - ((today.month, today.day) < (birth.month, birth.day))
    )
    return dict(species="cat", simulated_birth_date=birth.isoformat(), age_years=years)


class CatDemo(Clinic):
    def __init__(self, path, *, reception_required=()):
        super().__init__(path, reception_required=reception_required)
        with self.engine.begin() as conn:
            for old, (name, _) in CATS.items():
                values = {"old": old, "name": name}
                conn.execute(
                    text("""INSERT INTO pets(name, history, vaccination)
                    SELECT :name, history, vaccination FROM pets WHERE name=:old"""),
                    values,
                )
                conn.execute(text("UPDATE visits SET pet=:name WHERE pet=:old"), values)
                conn.execute(text("DELETE FROM pets WHERE name=:old"), values)

    def pets(self):
        births = dict(CATS.values())
        return [dict(pet, **details(births[pet["name"]])) for pet in super().pets()]

    def history(self, name):
        key = name.strip().casefold()
        for full, birth in CATS.values():
            if key in (full.casefold(), full.split()[0].casefold()):
                return [
                    dict(record, **details(birth)) for record in super().history(full)
                ]
        return []
