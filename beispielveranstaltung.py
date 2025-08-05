"""
Rechnungserstellung für die Akademie Ewaldshof e. V.


"""
import datetime
import pandas as pd
from pathlib import Path
import subprocess


def working_dir() -> Path:
    return Path(__file__).resolve().parent

def out_dir() -> Path:
    return working_dir() / "pdfs"

def get_template(name = "rechnung.tex") -> str:
    with (working_dir() / name).open() as f:
        return f.read()

def compile_tex(tex, name) -> Path:
    tex_path = out_dir() / f"{name}.tex"
    with tex_path.open("w") as f:
        f.write(tex)
    subprocess.call(f"cd {out_dir()}; rubber -d {tex_path}", shell=True)
    for suffix in {'.aux', '.log', '.out', '.rubbercache'}:
        tex_path.with_suffix(suffix).unlink(missing_ok=True)
    tex_path.with_suffix('.tex').unlink()
    return tex_path.with_suffix('.pdf')


mail_text = """Hey!

Schön, dass Du Dich für die Open Space Veranstaltung auf dem Ewaldshof angemeldet hast. https://www.ewaldshof.de/veranstaltung/open-space/

Bitte überweise in den nächsten zwei Wochen deinen gebotenen Betrag von {gesamt}:

An:       Akademie Ewaldshof e. V.
IBAN:     DE83 5185 0079 0027 2111 51
Referenz: {referenz}

Trete dieser Signal-Gruppe bei, um Dich mit Anderen zu vernetzen und weitere Infos zu bekommen. Wichtige Infos bekommst Du weiterhin per E-Mail. 
https://signal.group/test_link

Liebe Grüße
  ...
"""


def create_bill(row: pd.Series) -> Path:
    template = get_template()
    fälligkeit = datetime.date.today() + datetime.timedelta(days=14)
    summary = (
        "Rechnung für die Open Space Veranstaltung 2025 auf dem Ewaldshof. Die Beträge entsprechen deinen Geboten."
    ) # Bitte ersetzen
    for num_column in {'food', 'donation', 'sleep', 'extern', 'total'}:
        row[f'{num_column}_formatted'] = f"{row[num_column]:.2f} €".replace(".", ',')
    lines = f"Verpflegungs-Beitrag & {row['food_formatted']}"
    if row['sleep'] > 0:
        lines += f"\\\\ Übernachtungskosten & {row['sleep_formatted']}"
    if row["donation"] > 0:
        lines += f"\\\\ Spende {row['donation_formatted']}"
    if row['sleep'] > 0:
        lines += f"\\\\ Beitrag für die Workshopleitung & {row['extern_formatted']}"

    template = (
        template
        .replace("RECIPIENT", row["fullname"])
        .replace("RECIPADDRESS", "")
        .replace("REFERENZ", row["referenz"])
        .replace("HEUTE", datetime.date.today().isoformat())
        .replace("FÄLLIGKEITSDATUM", fälligkeit.isoformat())
        .replace("SUMMARY", summary)
        .replace("LINES", lines)
        .replace("TOTALAMOUNT", f"{row['total_formatted']}")
    )
    name = f"{row['referenz']}_{row['fullname'].replace(' ', '_')}"
    return compile_tex(template, name)


def sent_mail(row: pd.Series, file_name = None):
    if row["Status"] != "Einladen":
        print(f"{row['email']} schon eingeladen, abbruch")
        return
    subject = "Einladung zum OpenSpace 2025"
    body = mail_text.format(gesamt=row['total_formatted'], referenz=row['referenz'])
    attachment_option = f",attachment='{file_name}',bcc='ausgang.akademie_ewaldshof_e_v@belege.buchhaltungsbutler.de'" if file_name else ""
    subprocess.check_output(f"thunderbird -compose \"from='knut@4kiesel.de',to='{row['email']}',subject='{subject}',body='{body}'{attachment_option}\"", shell=True)


def main():
    # Rechnungen müssen durchgehend numeriert werden, es darf keine Lücke und keine Dopplung geben
    # Die neuste Rechnungsnummer kann vom Kassenhut erfragt werden
    first_reference_number = 167

    # Exportiert die editierte Datei als csv, und speichert sie lokal
    input_file = Path().home() / 'documents' / 'ewaldshof' / '2025-openspace' / 'OpenSpace Anmeldung (Editiert).csv'
    df = pd.read_csv(input_file)

    # Eventuell habt ihr andere Angaben, die ihr braucht
    # Die Umbenennungen erleichtern die Arbeit weiter unten
    df = df.rename(columns={
        'E-Mail-Adresse': 'email',
        'Vor- und Nachname': 'fullname',
        'Honorar für die Workshopleitung': 'extern',
        'Verpflegungs-Beitrag': 'food',
        'Übernachtungskosten': 'sleep',
        'Spende für Akademie Ewaldshof e. V.': 'donation'
    })
    df = df.fillna(value={"food": 0, "sleep": 0, "donation": 0, 'extern': 0})
    df["total"] = df["food"] + df["sleep"] + df["donation"] + df['extern']

    # Achtung: Habt ihr Dopplungen, solltet ihr das hier berüchsichtigen
    df["referenz_counter"] = range(first_reference_number, len(df) + first_reference_number)
    df["referenz"] = df["referenz_counter"].apply(lambda x: f'2025-{x:0>3}')  # Gegebenenfalls das Jahr anpassen

    for _, row in df.iterrows():
        if row["Status"] != "Einladen":
            continue
        bill_path = create_bill(row)
        sent_mail(row, bill_path)

if __name__ == "__main__":
    main()

