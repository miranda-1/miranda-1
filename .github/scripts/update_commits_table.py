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
    template = template.replace('<rect width="840" height="274" rx="11"/>',
                                '<path d="M0 0H840V263Q840 274 829 274H11Q0 274 0 263Z"/>')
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


def mobile_chart(days):
    """Duas semanas em duas linhas para manter as datas legíveis no celular."""
    peak = max(n for _, n in days)
    total = sum(n for _, n in days)
    active = sum(n > 0 for _, n in days)
    unit = "contribuição" if total == 1 else "contribuições"
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="780" height="664" viewBox="0 0 390 332">',
             '<title>Atividade no GitHub</title>',
             '<defs><linearGradient id="noite" x2="0" y2="1"><stop stop-color="#151f40"/><stop offset="1" stop-color="#435472"/></linearGradient></defs>',
             '<path fill="url(#noite)" d="M0 0H390V322Q390 332 380 332H10Q0 332 0 322Z"/>',
             '<circle cx="342" cy="41" r="23" fill="#ffdfaa"/>',
             '<path fill="#394968" d="M264 76L336 44L347 44L375 61L390 49V77Z"/>',
             '<path fill="#28385a" d="M0 332V234L93 196L188 211L266 193L390 218V322Q390 332 380 332Z"/>',
             '<text x="19" y="34" font-family="Georgia,serif" font-size="23" font-weight="bold" fill="#fbefd7">Atividade no GitHub</text>',
             f'<text x="19" y="62" font-family="Arial,sans-serif" font-size="15" fill="#fbefd7">{total} {unit} em {active} de 14 dias</text>',
             '<g font-family="monospace" text-anchor="middle" font-size="14" fill="#ffeccc">']
    for i, (d, n) in enumerate(days):
        x, base = 39 + i % 7 * 52, 159 + i // 7 * 136
        h = max(4, round(57 * n / (peak or 1))) if n else 2
        color = "#ff7766" if n and n == peak else "#f9dca1"
        parts.append(f'<rect x="{x-12}" y="{base-h}" width="24" height="{h}" rx="5" fill="{color}"/>')
        for y in range(base-h+6, base-2, 6):
            parts.append(f'<path d="M{x-12} {y}h24" stroke="#a14036" stroke-opacity=".4"/>')
        parts.append(f'<text x="{x}" y="{base-h-8}" font-weight="bold">{n}</text>')
        parts.append(f'<text x="{x}" y="{base+21}">{d:%d/%m}</text>')
    return "".join(parts) + "</g></svg>\n"


def summary(days):
    counts = ', '.join(f"{d:%d/%m} ({n})" for d,n in days)
    alt = f"Atividade no GitHub entre {days[0][0]:%d/%m/%Y} e {days[-1][0]:%d/%m/%Y}. Contribuições por dia. {counts}."
    return ('<a href="https://github.com/miranda-1/miranda-1/blob/main/PROJETOS.md#atividade-no-github" title="Ver a tabela de contribuições">'
            '<picture><source media="(max-width: 840px)" srcset="./assets/painel/noite-mobile.svg" />'
            f'<img src="./assets/painel/noite.svg" width="100%" align="top" alt="{alt}" /></picture></a>')


def update(calendar, today, readme):
    days = fortnight(calendar, today)
    text = readme.read_text(encoding="utf-8")
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END):
        raise ValueError("Confira os marcadores de atividade no README.")
    before, _, rest = text.partition(START)
    after = rest.partition(END)[2]
    updated = before + START + summary(days) + END + after
    guide = readme.parent / "PROJETOS.md"
    intro = guide.read_text(encoding="utf-8").partition("<!--TABELA-->")[0]
    rows = "\n".join(f"| {d:%d/%m/%Y} | {n} |" for d,n in days)
    table = "<!--TABELA-->\n\n| Data | Contribuições |\n| --- | ---: |\n" + rows + "\n"
    folder = readme.parent / "assets" / "painel"
    (folder / "noite.svg").write_text(skyline(days), encoding="utf-8")
    (folder / "noite-mobile.svg").write_text(mobile_chart(days), encoding="utf-8")
    guide.write_text(intro + table, encoding="utf-8")
    readme.write_text(updated, encoding="utf-8")


if __name__ == "__main__":
    update(fetch_calendar(), datetime.now(ZoneInfo("America/Campo_Grande")).date(),
           Path(os.getenv("README_PATH", "README.md")))
