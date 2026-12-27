"""Publica os commits dos últimos doze meses no perfil."""
from calendar import monthrange
from datetime import date, datetime, timedelta
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

START, END = "<!--ACTIVITY:START-->", "<!--ACTIVITY:END-->"
TABLE = "<!--TABELA-->"
TITLE = "Commits no ano"


def periods(today):
    """Doze intervalos contíguos de um mês, incluindo hoje, sem sobreposição."""
    ends = []
    for back in range(12, -1, -1):
        year, month = divmod(today.year * 12 + today.month - 1 - back, 12)
        month += 1
        last = monthrange(year, month)[1]
        day = last if today.day == monthrange(today.year, today.month)[1] else min(today.day, last)
        ends.append(date(year, month, day))
    return [(a + timedelta(days=1), b) for a, b in zip(ends, ends[1:])]


def fetch_counts(ranges):
    # A consulta pede apenas totais de commits. Uma única chamada para os 12 meses.
    fields = []
    for i, (start, end) in enumerate(ranges):
        fields.append(f'm{i}: contributionsCollection(from: "{start}T00:00:00Z", '
                      f'to: "{end}T23:59:59Z") {{ totalCommitContributions }}')
    query = 'query Activity($login: String!) { user(login: $login) { ' + ' '.join(fields) + ' } }'
    payload = {"query": query, "variables": {"login": os.getenv("GH_LOGIN", "miranda-1")}}
    request = Request("https://api.github.com/graphql", data=json.dumps(payload).encode(),
                      headers={"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
                               "Content-Type": "application/json"})
    with urlopen(request, timeout=60) as response:
        data = json.load(response)
    if data.get("errors"):
        raise RuntimeError("Falha na consulta dos commits. Mantendo o gráfico anterior.")
    user = data["data"]["user"]
    return [user[f"m{i}"]["totalCommitContributions"] for i in range(len(ranges))]


def number(count):
    return f"{count:,}".replace(",", ".")


def span(rows):
    return f"{rows[0][0]:%d/%m/%Y} a {rows[-1][1]:%d/%m/%Y}"


def chart(rows, mobile=False):
    total = number(sum(n for _, _, n in rows))
    peak = max(n for _, _, n in rows)
    caption = f"Últimos 12 meses · {span(rows)}"
    if mobile:
        template = f"""<svg xmlns="http://www.w3.org/2000/svg" width="780" height="682" viewBox="0 0 390 341" role="img" aria-labelledby="name">
<title id="name">{TITLE}</title>
<defs><linearGradient id="noite" x2="0" y2="1"><stop stop-color="#151f40"/><stop offset="1" stop-color="#435472"/></linearGradient></defs>
<path fill="url(#noite)" d="M0 0H390V331Q390 341 380 341H10Q0 341 0 331Z"/>
<circle cx="348" cy="40" r="22" fill="#ffdfaa"/>
<path fill="#394968" d="M265 78L341 43L351 43L375 60L390 49V78Z"/>
<path fill="#243253" d="M0 331V234L93 196L188 211L266 193L390 218V331Q390 341 380 341H10Q0 341 0 331Z"/>
<text x="18" y="34" font-family="Georgia,serif" font-size="23" font-weight="bold" fill="#fbefd7">{TITLE}</text>
<text x="228" y="34" font-family="Arial,sans-serif" font-size="23" font-weight="bold" fill="#ffab89">{total}</text>
<text x="18" y="62" font-family="Arial,sans-serif" font-size="14" fill="#fbefd7">{caption}</text>
<!--DATA--></svg>"""
        cols, x0, dx, base, height, radius, font = 6, 40, 62, 165, 65, 13, 14
    else:
        template = Path(__file__).with_name("noite.svg").read_text(encoding="utf-8")
        cols, x0, dx, base, height, radius, font = 12, 57, 66, 215, 89, 16, 17
    if template.count("<!--DATA-->") != 1:
        raise ValueError("Marcador do gráfico ausente ou repetido.")
    parts = []
    if not mobile:
        parts.extend([
            f'<text x="314" y="46" font-family="Arial,sans-serif" font-size="32" font-weight="bold" fill="#ffab89">{total}</text>',
            f'<text x="34" y="91" font-family="Arial,sans-serif" font-size="19" fill="#ffefd8">{caption}</text>',
        ])
    for b in ([base, base+134] if mobile else [base]):
        right = 371 if mobile else 816
        parts.append(f'<path d="M19 {b}H{right} M19 {b-height//2}H{right} M19 {b-height}H{right}" stroke="#fff0d6" stroke-opacity=".16" stroke-dasharray="4 6"/>')
    parts.append(f'<g text-anchor="middle" font-family="Arial,sans-serif" font-size="{font}">')
    for i, (start, end, count) in enumerate(rows):
        x, bottom = x0 + dx * (i % cols), base + 134 * (i // cols)
        h = max(3, round(height * count / peak)) if count else 0
        y = bottom - h
        color = "#ff7766" if count == peak else "#f9dca1"
        label = number(count)
        parts.append(f'<g><title>{start:%d/%m/%Y} a {end:%d/%m/%Y} · {label}</title>')
        if h:
            parts.append(f'<rect x="{x-radius}" y="{y}" width="{2*radius}" height="{h}" rx="{min(h/2, 7)}" fill="{color}"/>')
            for line in range(y+6, bottom-3, 7):
                parts.append(f'<path d="M{x-radius} {line}h{2*radius}" stroke="#a14036" stroke-opacity=".4"/>')
            if h >= 14:
                parts.append(f'<path d="M{x-8} {y}h16 M{x-8} {bottom}h16" stroke="#111831" stroke-width="3"/>')
        else:
            parts.append(f'<path d="M{x-12} {bottom}h24" stroke="#adb8cb" stroke-width="2"/>')
        size = min(font, round((dx-7)/(.62*len(label))))
        parts.append(f'<text x="{x}" y="{y-9}" font-size="{size}" fill="#fff6e9" stroke="#192346" stroke-width="3" paint-order="stroke" font-weight="bold">{label}</text>')
        parts.append(f'<text x="{x}" y="{bottom+23}" fill="#ffefd8">{end:%d/%m}</text></g>')
    return template.replace("<!--DATA-->", "\n".join(parts + ["</g>"])).rstrip() + "\n"


def update(counts, today, readme):
    if len(counts) != 12 or any(type(n) is not int or n < 0 for n in counts):
        raise ValueError("Contagem incompleta ou inválida. Mantendo a versão anterior.")
    rows = [(a, b, n) for (a, b), n in zip(periods(today), counts)]
    total = number(sum(counts))
    guide = readme.parent / "PROJETOS.md"
    text = readme.read_text(encoding="utf-8")
    details = guide.read_text(encoding="utf-8")
    if (text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END)
            or details.count(TABLE) != 1):
        raise ValueError("Confira os marcadores de atividade.")
    intro = details.partition(TABLE)[0].replace("## Atividade no GitHub", "## Commits no ano")
    table = [f"**{total} commits** de {span(rows)}.",
             "Cada barra mostra os commits de um mês e indica a data final do período. "
             "A contagem inclui os commits que o GitHub atribui ao perfil e disponibiliza para esta automação.",
             "| Início | Fim | Commits |\n| --- | --- | ---: |\n" +
             "\n".join(f"| {a:%d/%m/%Y} | {b:%d/%m/%Y} | {number(n)} |" for a, b, n in rows) +
             f"\n| **Total** | | **{total}** |"]
    alt = f"{TITLE} · {total} de {span(rows)}. Abrir a tabela com os 12 períodos mensais."
    panel = ('<a href="https://github.com/miranda-1/miranda-1/blob/main/PROJETOS.md#commits-no-ano" title="Ver os commits por mês">'
             '<picture><source media="(max-width: 840px)" srcset="./assets/painel/noite-mobile.svg?v=ano" />'
             f'<img src="./assets/painel/noite.svg?v=ano" width="100%" align="top" alt="{alt}" /></picture></a>')
    updated = text.partition(START)[0] + START + panel + END + text.partition(END)[2]
    folder = readme.parent / "assets" / "painel"
    outputs = {folder/"noite.svg": chart(rows), folder/"noite-mobile.svg": chart(rows, True),
               guide: intro + TABLE + "\n\n" + "\n\n".join(table) + "\n", readme: updated}
    for path, content in outputs.items():
        path.write_text(content, encoding="utf-8")


if __name__ == "__main__":
    today = datetime.now(ZoneInfo("America/Campo_Grande")).date()
    update(fetch_counts(periods(today)), today, Path(os.getenv("README_PATH", "README.md")))
