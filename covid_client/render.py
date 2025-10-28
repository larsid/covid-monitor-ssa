from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, List


@dataclass(frozen=True)
class CountryRow:
    name: str
    slug: str
    total_confirmed: int
    new_confirmed: int
    total_deaths: int
    new_deaths: int


@dataclass(frozen=True)
class HistoryRow:
    date: datetime | None
    confirmed: int
    new_confirmed: int | None
    deaths: int
    new_deaths: int | None
    recovered: int
    active: int


def render_index(
    *,
    query: str,
    global_stats: dict,
    countries: Iterable[CountryRow],
    data_source: str,
) -> str:
    countries_rows = "\n".join(_render_country_row(country) for country in countries) or _render_empty_row(query)
    cards = "".join(
        [
            _render_card("Total confirmed", global_stats.get("TotalConfirmed", 0)),
            _render_card("New confirmed", global_stats.get("NewConfirmed", 0)),
            _render_card("Total deaths", global_stats.get("TotalDeaths", 0)),
            _render_card("New deaths", global_stats.get("NewDeaths", 0)),
        ]
    )
    clear_link = "<a class='reset' href='/'>Clear</a>" if query else ""
    return _render_base(
        title="COVID Monitor",
        body=f"""
<section class=\"summary\">
  <h2>Global snapshot</h2>
  <div class=\"grid\">{cards}</div>
</section>
<section class=\"countries\">
  <div class=\"section-header\">
    <h2>Countries</h2>
    <form class=\"search\" method=\"get\" action=\"/\">
      <label for=\"search\">Search</label>
      <input id=\"search\" type=\"search\" name=\"q\" value=\"{_escape(query)}\" placeholder=\"Brazil, Italy, US...\">
      <button type=\"submit\">Filter</button>
      {clear_link}
    </form>
  </div>
  <div class=\"table-wrapper\">
    <table>
      <thead>
        <tr>
          <th scope=\"col\">Country</th>
          <th scope=\"col\">Total confirmed</th>
          <th scope=\"col\">New confirmed</th>
          <th scope=\"col\">Total deaths</th>
          <th scope=\"col\">New deaths</th>
        </tr>
      </thead>
      <tbody>
        {countries_rows}
      </tbody>
    </table>
  </div>
</section>
""",
        data_source=data_source,
    )


def render_country(
    *,
    slug: str,
    latest: dict,
    history: List[HistoryRow],
    data_source: str,
) -> str:
    title = latest.get("Country") or slug.replace("-", " ").title()
    history_rows = "\n".join(_render_history_row(item) for item in history)
    last_date = history[-1].date.strftime("%d %b %Y") if history and history[-1].date else "Unknown"
    cards = "".join(
        [
            _render_card("Total confirmed", latest.get("Confirmed", 0)),
            _render_card("Total deaths", latest.get("Deaths", 0)),
            _render_card("Total recovered", latest.get("Recovered", 0)),
            _render_card("Active cases", latest.get("Active", 0)),
        ]
    )
    return _render_base(
        title=f"{title} – COVID Monitor",
        body=f"""
<section class=\"country-header\">
  <h2>{_escape(title)}</h2>
  <p class=\"subtitle\">Latest update: {last_date}</p>
  <div class=\"grid\">{cards}</div>
</section>
<section class=\"history\">
  <h3>Recent 14-day trend</h3>
  <div class=\"table-wrapper\">
    <table>
      <thead>
        <tr>
          <th scope=\"col\">Date</th>
          <th scope=\"col\">Confirmed</th>
          <th scope=\"col\">Δ Confirmed</th>
          <th scope=\"col\">Deaths</th>
          <th scope=\"col\">Δ Deaths</th>
          <th scope=\"col\">Recovered</th>
          <th scope=\"col\">Active</th>
        </tr>
      </thead>
      <tbody>
        {history_rows}
      </tbody>
    </table>
  </div>
</section>
""",
        data_source=data_source,
    )


def render_error(message: str, *, status: str, data_source: str) -> str:
    return _render_base(
        title=f"Error – COVID Monitor",
        body=f"""
<section class=\"error\">
  <h2>Something went wrong</h2>
  <p>{_escape(message)}</p>
  <p><a href=\"/\">Return to the dashboard</a></p>
</section>
""",
        data_source=data_source,
        status=status,
    )


def _render_card(label: str, value: int | float) -> str:
    return f"<article class=\"card\"><h3>{_escape(label)}</h3><p class=\"metric\">{_format_number(value)}</p></article>"


def _render_country_row(country: CountryRow) -> str:
    return (
        "<tr>"
        f"<th scope=\"row\"><a href=\"/countries/{_escape(country.slug)}\">{_escape(country.name)}</a></th>"
        f"<td>{_format_number(country.total_confirmed)}</td>"
        f"<td>{_format_number(country.new_confirmed)}</td>"
        f"<td>{_format_number(country.total_deaths)}</td>"
        f"<td>{_format_number(country.new_deaths)}</td>"
        "</tr>"
    )


def _render_history_row(item: HistoryRow) -> str:
    date = item.date.strftime("%d %b %Y") if item.date else "Unknown"
    confirmed_delta = _format_delta(item.new_confirmed)
    deaths_delta = _format_delta(item.new_deaths)
    return (
        "<tr>"
        f"<th scope=\"row\">{date}</th>"
        f"<td>{_format_number(item.confirmed)}</td>"
        f"<td>{confirmed_delta}</td>"
        f"<td>{_format_number(item.deaths)}</td>"
        f"<td>{deaths_delta}</td>"
        f"<td>{_format_number(item.recovered)}</td>"
        f"<td>{_format_number(item.active)}</td>"
        "</tr>"
    )


def _render_empty_row(query: str) -> str:
    escaped = _escape(query)
    return f"<tr><td colspan=\"5\" class=\"empty\">No countries match \"{escaped}\".</td></tr>"


def _format_number(value: int | float | None) -> str:
    try:
        number = float(value or 0)
    except (TypeError, ValueError):
        return "-"
    if number.is_integer():
        return f"{int(number):,}"
    return f"{number:,.2f}"


def _format_delta(value: int | None) -> str:
    if value is None:
        return "—"
    sign = "+" if value >= 0 else ""
    return f"{sign}{_format_number(value)}"


def _escape(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#x27;")
    )


def _render_base(*, title: str, body: str, data_source: str, status: str | None = None) -> str:
    style = _BASE_STYLES
    status_attr = f" data-status=\"{status}\"" if status else ""
    return f"""<!doctype html>
<html lang=\"en\"{status_attr}>
  <head>
    <meta charset=\"utf-8\">
    <title>{_escape(title)}</title>
    <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">
    <style>{style}</style>
  </head>
  <body>
    <header class=\"site-header\">
      <div class=\"container\">
        <h1><a href=\"/\">COVID Monitor</a></h1>
        <p class=\"subtitle\">Server-side monitoring dashboard for the COVID API</p>
      </div>
    </header>
    <main class=\"container\">
      {body}
    </main>
    <footer class=\"site-footer\">
      <div class=\"container\">
        <p>Data provided by <code>{_escape(data_source)}</code></p>
      </div>
    </footer>
  </body>
</html>"""


_BASE_STYLES = """:root {color-scheme: light dark;font-family: 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;line-height: 1.5;font-size: 16px;--bg: #0f172a;--fg: #f8fafc;--card-bg: rgba(255, 255, 255, 0.1);--border: rgba(148, 163, 184, 0.3);--accent: #38bdf8;}body {margin: 0;background: var(--bg);color: var(--fg);}a {color: var(--accent);text-decoration: none;}a:hover,a:focus {text-decoration: underline;}.container {max-width: 1200px;margin: 0 auto;padding: 1.5rem;}.site-header,.site-footer {background: rgba(15, 23, 42, 0.85);border-bottom: 1px solid var(--border);}.site-footer {border-top: 1px solid var(--border);border-bottom: none;}.site-header h1 {margin: 0;font-size: 1.75rem;}.site-header .subtitle {margin: 0.25rem 0 0;color: #cbd5f5;}.summary h2,.countries h2,.country-header h2,.history h3 {margin-top: 0;}.grid {display: grid;grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));gap: 1rem;}.card {background: var(--card-bg);padding: 1.5rem;border-radius: 0.75rem;border: 1px solid var(--border);backdrop-filter: blur(12px);}.card .metric {margin: 0.5rem 0 0;font-size: 1.75rem;font-weight: 600;}.section-header {display: flex;flex-wrap: wrap;justify-content: space-between;align-items: center;gap: 1rem;}.search {display: flex;align-items: center;gap: 0.5rem;}.search input[type='search'] {padding: 0.5rem 0.75rem;border-radius: 0.5rem;border: 1px solid var(--border);background: rgba(15, 23, 42, 0.4);color: var(--fg);}.search button,.search .reset {padding: 0.5rem 0.75rem;border-radius: 0.5rem;border: 1px solid transparent;background: var(--accent);color: #0f172a;font-weight: 600;cursor: pointer;}.search .reset {background: transparent;color: var(--accent);border-color: var(--accent);}.table-wrapper {overflow-x: auto;margin-top: 1rem;}table {width: 100%;border-collapse: collapse;min-width: 600px;}th,td {padding: 0.75rem 1rem;border-bottom: 1px solid var(--border);text-align: left;}th {font-weight: 600;}tbody tr:hover {background: rgba(148, 163, 184, 0.1);}.empty {text-align: center;padding: 2rem 1rem;font-style: italic;}.error {background: var(--card-bg);border: 1px solid var(--border);padding: 2rem;border-radius: 0.75rem;}@media (max-width: 640px) {.search {flex-direction: column;align-items: stretch;}.search input[type='search'],.search button,.search .reset {width: 100%;}}"""
