import json
import random
from datetime import date, timedelta
from pathlib import Path

from faker import Faker
from jinja2 import Template

# Output paths relative to doctriage/eval/
EVAL_DIR = Path(__file__).resolve().parent
DATA_DIR = EVAL_DIR / "data"
LETTERS_DIR = DATA_DIR / "letters"

# Fixed seed for reproducible datasets across runs
SEED = 42
random.seed(SEED)
fake = Faker("de_DE")
Faker.seed(SEED)

# Anchor date for deterministic relative deadlines
BASE_DATE = date(2026, 12, 19)


def fmt_de_date(d: date) -> str:
    """Format date as DD.MM.YYYY (standard German letter format)."""
    return d.strftime("%d.%m.%Y")


def fmt_de_eur(amount: float) -> str:
    """Format float as German Euro string (e.g., 189,50)."""
    return f"{amount:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def build_mahnung(idx: int) -> dict:
    days_until_due = random.choice([3, 5, 7])
    due_date = BASE_DATE + timedelta(days=days_until_due)
    principal = round(random.uniform(45.0, 420.0), 2)
    fee = random.choice([2.50, 5.00, 7.50])
    total = round(principal + fee, 2)
    sender = fake.company()
    recipient = fake.name()
    inv_no = f"2026-{random.randint(1000, 9999)}"

    tpl = Template("""{{ sender }}
{{ address }}

{{ recipient }}
{{ rec_address }}

Datum: {{ today }}
Kundennummer: {{ cust_no }}

Letzte Mahnung vor Liefersperre / Inkasso

Sehr geehrte(r) {{ recipient }},

trotz unserer vorherigen Zahlungserinnerung konnten wir bis heute keinen Zahlungseingang für die Rechnung Nr. {{ inv_no }} in Höhe von {{ principal_str }} EUR feststellen.

Bitte überweisen Sie den Gesamtbetrag inklusive {{ fee_str }} EUR Mahngebühr (insgesamt {{ total_str }} EUR) bis spätestens zum {{ due_str }} auf unser unten genanntes Konto.

Sollte kein Zahlungseingang erfolgen, sehen wir uns gezwungen, weitere rechtliche Schritte einzuleiten.

Mit freundlichen Grüßen
{{ sender }}""")

    text = tpl.render(
        sender=sender,
        address=fake.address().replace("\n", ", "),
        recipient=recipient,
        rec_address=fake.address().replace("\n", ", "),
        today=fmt_de_date(BASE_DATE),
        cust_no=random.randint(100000, 999999),
        inv_no=inv_no,
        principal_str=fmt_de_eur(principal),
        fee_str=fmt_de_eur(fee),
        total_str=fmt_de_eur(total),
        due_str=fmt_de_date(due_date),
    )

    return {
        "id": f"letter_{idx:03d}_mahnung",
        "text": text,
        "expected": {
            "letter_type": "mahnung",
            "urgency": "high",
            "sender_name": sender,
            "deadline_dates": [due_date.isoformat()],
            "amounts": [principal, fee, total],
        },
    }


def build_kuendigung(idx: int) -> dict:
    days_until_end = random.choice([5, 14, 30, 60])
    end_date = BASE_DATE + timedelta(days=days_until_end)
    urgency = "high" if days_until_end <= 7 else ("medium" if days_until_end <= 30 else "low")
    sender = fake.company()
    recipient = fake.name()
    contract_no = f"V-{random.randint(10000, 99999)}"
    subject = random.choice(["Fitnessstudio-Vertrag", "Internetvertrag", "Mietverhältnis", "Zeitschriftenabonnement"])

    tpl = Template("""{{ sender }}
{{ address }}

Datum: {{ today }}
Vertragsnummer: {{ contract_no }}

Bestätigung der Kündigung – {{ subject }}

Sehr geehrte(r) {{ recipient }},

hiermit bestätigen wir den Erhalt Ihrer Kündigung für Ihren {{ subject }} (Vertragsnummer {{ contract_no }}).
Ihr Vertrag endet fristgerecht zum {{ end_str }}.

Bitte senden Sie etwaige Leihgeräte bis spätestens zum {{ end_str }} an unsere Geschäftsadresse zurück.

Mit freundlichen Grüßen
{{ sender }}""")

    text = tpl.render(
        sender=sender,
        address=fake.address().replace("\n", ", "),
        today=fmt_de_date(BASE_DATE),
        contract_no=contract_no,
        subject=subject,
        recipient=recipient,
        end_str=fmt_de_date(end_date),
    )

    return {
        "id": f"letter_{idx:03d}_kuendigung",
        "text": text,
        "expected": {
            "letter_type": "kuendigung",
            "urgency": "high",  # System prompt classifies Kündigung as high urgency
            "sender_name": sender,
            "deadline_dates": [end_date.isoformat()],
            "amounts": [],
        },
    }


def build_behoerde(idx: int) -> dict:
    sender = random.choice([
        f"Finanzamt {fake.city()}",
        f"Ausländerbehörde {fake.city()}",
        f"Bürgeramt {fake.city()}",
        f"Jobcenter {fake.city()}",
    ])
    days_until_due = random.choice([7, 14, 21, 30])
    due_date = BASE_DATE + timedelta(days=days_until_due)
    urgency = "high" if days_until_due <= 7 else "medium"
    recipient = fake.name()
    file_ref = f"AZ: {random.randint(10, 99)}/{random.randint(1000, 9999)}/2026"
    doc_requested = random.choice([
        "eine aktuelle Meldebescheinigung",
        "die Einkommensteuererklärung 2025",
        "einen aktuellen Arbeitsvertrag",
        "einen Nachweis über Ihren Krankenversicherungsschutz",
    ])

    tpl = Template("""{{ sender }}
{{ address }}

Datum: {{ today }}
Aktenzeichen: {{ file_ref }}

Aufforderung zur Mitwirkung

Sehr geehrte(r) {{ recipient }},

zur weiteren Bearbeitung Ihres Antrags benötigen wir noch {{ doc_requested }}.
Bitte reichen Sie die genannten Unterlagen bis spätestens zum {{ due_str }} schriftlich oder über unser Online-Portal ein.

Bei fehlender Mitwirkung bis zu diesem Termin kann Ihr Antrag abgelehnt werden.

Mit freundlichen Grüßen
Im Auftrag
{{ sender }}""")

    text = tpl.render(
        sender=sender,
        address=fake.address().replace("\n", ", "),
        today=fmt_de_date(BASE_DATE),
        file_ref=file_ref,
        recipient=recipient,
        doc_requested=doc_requested,
        due_str=fmt_de_date(due_date),
    )

    return {
        "id": f"letter_{idx:03d}_behoerde",
        "text": text,
        "expected": {
            "letter_type": "behoerde",
            "urgency": urgency,
            "sender_name": sender,
            "deadline_dates": [due_date.isoformat()],
            "amounts": [],
        },
    }


def build_rechnung(idx: int) -> dict:
    days_until_due = random.choice([14, 21, 30])
    due_date = BASE_DATE + timedelta(days=days_until_due)
    amount = round(random.uniform(19.99, 650.00), 2)
    sender = fake.company()
    recipient = fake.name()
    inv_no = f"RE-{random.randint(10000, 99999)}"
    service = random.choice(["Stromlieferung", "Mobilfunktarif", "Krankenversicherungsbeitrag", "Wartungsservice"])

    tpl = Template("""{{ sender }}
{{ address }}

Datum: {{ today }}
Rechnungsnummer: {{ inv_no }}

Rechnung für {{ service }}

Sehr geehrte(r) {{ recipient }},

für die vereinbarte Leistung ({{ service }}) erlauben wir uns, Ihnen den folgenden Betrag in Rechnung zu stellen:

Gesamtbetrag inkl. MwSt.: {{ amount_str }} EUR

Bitte überweisen Sie den Betrag von {{ amount_str }} EUR bis zum {{ due_str }} unter Angabe der Rechnungsnummer {{ inv_no }}.

Vielen Dank für Ihr Vertrauen.
{{ sender }}""")

    text = tpl.render(
        sender=sender,
        address=fake.address().replace("\n", ", "),
        today=fmt_de_date(BASE_DATE),
        inv_no=inv_no,
        service=service,
        recipient=recipient,
        amount_str=fmt_de_eur(amount),
        due_str=fmt_de_date(due_date),
    )

    return {
        "id": f"letter_{idx:03d}_rechnung",
        "text": text,
        "expected": {
            "letter_type": "rechnung",
            "urgency": "medium",
            "sender_name": sender,
            "deadline_dates": [due_date.isoformat()],
            "amounts": [amount],
        },
    }


def build_vertrag(idx: int) -> dict:
    days_effective = random.choice([35, 45, 60])
    eff_date = BASE_DATE + timedelta(days=days_effective)
    new_price = round(random.uniform(29.99, 99.90), 2)
    sender = fake.company()
    recipient = fake.name()

    tpl = Template("""{{ sender }}
{{ address }}

Datum: {{ today }}

Information über eine Vertragsanpassung

Sehr geehrte(r) {{ recipient }},

wir passen unsere Allgemeinen Geschäftsbedingungen und den monatlichen Grundpreis zum {{ eff_str }} an.
Der neue monatliche Grundpreis beträgt ab diesem Datum {{ price_str }} EUR.

Sofern Sie dieser Änderung nicht innerhalb der gesetzlichen Frist widersprechen, gelten die neuen Bedingungen automatisch ab dem {{ eff_str }}.

Mit freundlichen Grüßen
{{ sender }}""")

    text = tpl.render(
        sender=sender,
        address=fake.address().replace("\n", ", "),
        today=fmt_de_date(BASE_DATE),
        recipient=recipient,
        eff_str=fmt_de_date(eff_date),
        price_str=fmt_de_eur(new_price),
    )

    return {
        "id": f"letter_{idx:03d}_vertrag",
        "text": text,
        "expected": {
            "letter_type": "vertrag",
            "urgency": "low",
            "sender_name": sender,
            "deadline_dates": [eff_date.isoformat()],
            "amounts": [new_price],
        },
    }


def build_sonstiges(idx: int) -> dict:
    sender = fake.company()
    recipient = fake.name()
    topic = random.choice([
        "Änderung unserer Öffnungszeiten",
        "Umzug unserer Geschäftsstelle",
        "Informationen zur neuen App-Version",
    ])

    tpl = Template("""{{ sender }}
{{ address }}

Datum: {{ today }}

Kundeninformation: {{ topic }}

Sehr geehrte(r) {{ recipient }},

wir möchten Sie heute unverbindlich über folgende Neuerung informieren: {{ topic }}.
Für Sie besteht derzeit kein Handlungsbedarf. Alle bestehenden Vereinbarungen bleiben unverändert bestehen.

Bei Rückfragen steht Ihnen unser Kundenservice jederzeit gerne zur Verfügung.

Freundliche Grüße
{{ sender }}""")

    text = tpl.render(
        sender=sender,
        address=fake.address().replace("\n", ", "),
        today=fmt_de_date(BASE_DATE),
        topic=topic,
        recipient=recipient,
    )

    return {
        "id": f"letter_{idx:03d}_sonstiges",
        "text": text,
        "expected": {
            "letter_type": "sonstiges",
            "urgency": "low",
            "sender_name": sender,
            "deadline_dates": [],
            "amounts": [],
        },
    }


def generate_dataset(counts: dict[str, int] | None = None) -> None:
    if counts is None:
        counts = {
            "mahnung": 12,
            "kuendigung": 10,
            "behoerde": 12,
            "rechnung": 12,
            "vertrag": 10,
            "sonstiges": 9,
        }

    builders = {
        "mahnung": build_mahnung,
        "kuendigung": build_kuendigung,
        "behoerde": build_behoerde,
        "rechnung": build_rechnung,
        "vertrag": build_vertrag,
        "sonstiges": build_sonstiges,
    }

    LETTERS_DIR.mkdir(parents=True, exist_ok=True)
    records: list[dict] = []
    idx = 1

    for letter_type, count in counts.items():
        builder = builders[letter_type]
        for _ in range(count):
            record = builder(idx)
            records.append(record)
            (LETTERS_DIR / f"{record['id']}.txt").write_text(record["text"], encoding="utf-8")
            idx += 1

    random.shuffle(records)

    dataset_path = DATA_DIR / "dataset.jsonl"
    with dataset_path.open("w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    print(f"Generated {len(records)} synthetic letters in {DATA_DIR}")
    for k, v in counts.items():
        print(f"  - {k}: {v}")


if __name__ == "__main__":
    generate_dataset()