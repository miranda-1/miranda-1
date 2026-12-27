"""Atualiza o gráfico e o resumo de contribuições do README pelo GitHub Actions."""
from datetime import date, datetime, timedelta
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

QUERY = """
query Activity($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""
START = "<!--ACTIVITY:START-->"
END = "<!--ACTIVITY:END-->"


def fetch_calendar():
    payload = {"query": QUERY, "variables": {"login": os.getenv("GH_LOGIN", "miranda-1")}}
    request = Request("https://api.github.com/graphql", data=json.dumps(payload).encode(),
                      headers={"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
                               "Content-Type": "application/json"})
    with urlopen(request, timeout=30) as response:
        data = json.load(response)
    if data.get("errors"):
        raise RuntimeError("O GitHub não retornou o calendário completo.")
    weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return {date.fromisoformat(d["date"]): d["contributionCount"]
            for week in weeks for d in week["contributionDays"]}


def fortnight(calendar, today):
    dates = [today - timedelta(days=n) for n in reversed(range(14))]
    if any(type(calendar.get(d)) is not int or calendar[d] < 0 for d in dates):
        raise ValueError("Calendário incompleto ou inválido. Mantendo a versão anterior.")
    return [(d, calendar[d]) for d in dates]


def skyline(days):
    """Sobrepõe o gráfico ao cenário. Todos os dias usam a mesma escala."""
    peak = max(n for _, n in days)
    total = sum(n for _, n in days)
    active = sum(n > 0 for _, n in days)
    unit = "contribuição" if total == 1 else "contribuições"
    template = Path(__file__).with_name("noite.svg").read_text(encoding="utf-8")
    if template.count("<!--DATA-->") != 1:
        raise ValueError("O cenário deve conter um marcador de dados.")
    parts = [f'<text x="34" y="91" font-family="Arial,sans-serif" font-size="18" fill="#ffefd8">'
             f'{total} {unit} em {active} de 14 dias · {days[0][0]:%d/%m} a {days[-1][0]:%d/%m/%Y}</text>',
             '<path d="M24 215H816 M24 169H816 M24 123H816" stroke="#fff0d6" stroke-opacity=".16" stroke-dasharray="4 6"/>',
             '<g text-anchor="middle" font-family="monospace" font-size="16">']
    for i, (d, count) in enumerate(days):
        x = 56 + 56 * i
        h = max(3, round(92 * count / (peak or 1))) if count else 0
        y = 215 - h
        color = "#ff7766" if count == peak and peak else "#f9dca1"
        parts.append(f'<g><title>{d:%d/%m/%Y} · {count}</title>')
        if h:
            parts.append(f'<rect x="{x-15}" y="{y}" width="30" height="{h}" rx="{min(h/2, 7)}" fill="{color}"/>')
            for row in range(y+6, 212, 7):
                parts.append(f'<path d="M{x-15} {row}h30" stroke="#a14036" stroke-opacity=".4"/>')
            if h >= 14:
                parts.append(f'<path d="M{x-8} {y}h16 M{x-8} 215h16" stroke="#111831" stroke-width="3"/>')
        else:
            parts.append(f'<path d="M{x-12} 215h24" stroke="#adb8cb" stroke-width="2"/>')
        parts.append(f'<text x="{x}" y="{y-9}" fill="#fff6e9" stroke="#192346" stroke-width="3" paint-order="stroke" font-weight="bold">{count}</text>')
        parts.append(f'<text x="{x}" y="241" fill="#ffefd8">{d:%d/%m}</text></g>')
    parts.append("</g>")
    return template.replace("<!--DATA-->", "\n".join(parts)) + "\n"


def summary(days):
    total = sum(n for _, n in days)
    active = sum(n > 0 for _, n in days)
    period = f"{days[0][0]:%d/%m} a {days[-1][0]:%d/%m/%Y}"
    unit = "contribuição" if total == 1 else "contribuições"
    alt = f"Atividade no GitHub. {total} {unit} em {active} de 14 dias, de {period}."
    rows = "\n".join(f"| {d:%d/%m/%Y} | {n} |" for d, n in days)
    return (f'<img src="./assets/lanternas.svg" width="100%" alt="{alt}" />\n\n'
            '<details>\n<summary>Ver contribuições por dia</summary>\n\n'
            f'{total} {unit} em {active} de 14 dias · {period}\n\n'
            f'| Data | Contribuições |\n| --- | ---: |\n{rows}\n\n</details>')


def update(calendar, today, readme):
    days = fortnight(calendar, today)
    text = readme.read_text(encoding="utf-8")
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END):
        raise ValueError("Confira os marcadores de atividade no README.")
    before, _, rest = text.partition(START)
    after = rest.partition(END)[2]
    updated = before + START + "\n\n" + summary(days) + "\n\n" + END + after
    (readme.parent / "assets" / "lanternas.svg").write_text(skyline(days), encoding="utf-8")
    readme.write_text(updated, encoding="utf-8")


if __name__ == "__main__":
    update(fetch_calendar(), datetime.now(ZoneInfo("America/Campo_Grande")).date(),
           Path(os.getenv("README_PATH", "README.md")))
