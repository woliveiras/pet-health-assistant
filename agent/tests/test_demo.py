from pet_health.demo import CatDemo


def test_demo_names_and_persistence(tmp_path):
    path = tmp_path / "cats.sqlite"
    demo = CatDemo(path)
    cats = {p["name"]: p for p in demo.pets()}
    assert {name: cat["age_years"] for name, cat in cats.items()} == {
        "Kleber Maurício": 10,
        "Kassandra Helenna": 6,
        "Geremmyas Eduardo": 6,
        "Olga": 1,
    }
    assert (
        cats["Kassandra Helenna"]["simulated_birth_date"]
        == cats["Geremmyas Eduardo"]["simulated_birth_date"]
    )
    assert demo.history("Olga")[0]["simulated_birth_date"] == "2024-12-20"
    assert demo.history("KASSANDRA") == demo.history("Kassandra Helenna")
    assert demo.history("kleber")[0]["name"] == "Kleber Maurício"
    assert demo.change(102, 3, lambda _: True)["status"] == "moved"
    assert CatDemo(path).visits() == demo.visits()
