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
    peak = max(n for _, n in days)
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 158" width="840" height="158" role="img" aria-labelledby="chart">',
             '<title id="chart">Contribuições diárias de miranda-1</title>',
             '<defs><linearGradient id="sky" x2="0" y2="1"><stop stop-color="#171334"/><stop offset="1" stop-color="#422968"/></linearGradient></defs>',
             '<rect width="840" height="158" rx="12" fill="url(#sky)"/>',
             '<path d="M14 122H826 M14 82H826 M14 42H826" stroke="#af97ea" stroke-opacity=".15" stroke-dasharray="3 5"/>',
             '<g text-anchor="middle" font-family="monospace" font-size="16">']
    for i, (d, count) in enumerate(days):
        x = 43 + 58 * i
        h = max(3, round(84 * count / (peak or 1))) if count else 0
        y = 122 - h
        color = "#78f4cf" if count == peak and peak else "#b99aff"
        parts.append(f'<g><title>{d:%d/%m/%Y} · {count}</title>')
        if h:
            parts.append(f'<rect x="{x-18}" y="{y}" width="36" height="{h}" fill="{color}"/>')
            parts.append(f'<rect x="{x+11}" y="{y}" width="7" height="{h}" fill="#1c1235" opacity=".24"/>')
            windows = "".join(f"M{x+dx} {wy}h5v4h-5z" for wy in range(y+6, 119, 10)
                              for dx in (-13, -5, 3) if (dx+wy+i) % 7 > 1)
            if windows:
                parts.append(f'<path d="{windows}" fill="#251b4a" opacity=".64"/>')
        else:
            parts.append(f'<path d="M{x-18} 122h36" stroke="#907cb3" stroke-width="2"/>')
        parts.append(f'<text x="{x}" y="{y-9}" fill="#fff6e9" font-weight="bold">{count}</text>')
        parts.append(f'<text x="{x}" y="145" fill="#e0d5f8">{d:%d/%m}</text></g>')
    return "\n".join(parts + ["</g></svg>", ""])


def summary(days):
    total = sum(n for _, n in days)
    active = sum(n > 0 for _, n in days)
    period = f"{days[0][0]:%d/%m} a {days[-1][0]:%d/%m/%Y}"
    unit = "contribuição" if total == 1 else "contribuições"
    alt = "Contribuições por dia. " + ", ".join(f"{d:%d/%m} ({n})" for d, n in days)
    return (f"**{total} {unit}** em **{active} de 14 dias** · {period}\n\n"
            f'<img src="./assets/atividade.svg" width="100%" alt="{alt}" />')


def update(calendar, today, readme):
    days = fortnight(calendar, today)
    text = readme.read_text(encoding="utf-8")
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END):
        raise ValueError("Confira os marcadores de atividade no README.")
    before, _, rest = text.partition(START)
    after = rest.partition(END)[2]
    updated = before + START + "\n\n" + summary(days) + "\n\n" + END + after
    (readme.parent / "assets" / "atividade.svg").write_text(skyline(days), encoding="utf-8")
    readme.write_text(updated, encoding="utf-8")


if __name__ == "__main__":
    update(fetch_calendar(), datetime.now(ZoneInfo("America/Campo_Grande")).date(),
           Path(os.getenv("README_PATH", "README.md")))
