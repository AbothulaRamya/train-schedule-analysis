"""Small web-style dashboard for querying route matches without external dependencies."""

from __future__ import annotations

import html
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pandas as pd

from src.level4_route_enquiry import find_trains_between_stations
from src.level2_simple_processing import build_station_frequency
from src.level5_visual_analysis import build_route_summary_for_visuals


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA = PROJECT_ROOT / "data" / "processed" / "verified_schedule.csv"


def build_station_suggestion_list(schedule: pd.DataFrame) -> list[str]:
    """Build a cleaned list of station names for the dashboard autocomplete."""
    if schedule.empty or "Station_Name" not in schedule.columns:
        return []

    names: list[str] = []
    for value in schedule["Station_Name"].dropna().astype(str):
        cleaned = " ".join(value.strip().split())
        if cleaned and cleaned not in names:
            names.append(cleaned)
    return sorted(names, key=lambda item: item.casefold())


def build_dashboard_analytics(schedule: pd.DataFrame) -> dict[str, object]:
    """Build route and station metrics for the dashboard analytics view."""
    route_summary = build_route_summary_for_visuals(schedule)
    station_frequency = build_station_frequency(schedule)
    route_counts = route_summary["Route_Type"].value_counts()
    return {
        "route_count": len(route_summary),
        "station_count": int(schedule["Station_Code"].nunique()),
        "schedule_rows": len(schedule),
        "route_counts": {name: int(route_counts.get(name, 0)) for name in ("Short", "Medium", "Long")},
        "top_stations": [
            {
                "name": str(row.Station_Name),
                "code": str(row.Station_Code),
                "frequency": int(row.Train_Frequency),
            }
            for row in station_frequency.head(8).itertuples(index=False)
        ],
    }


def build_station_query_summary(schedule: pd.DataFrame, start_station: str, end_station: str) -> dict[str, object]:
    """Return a summary dictionary that describes the train matches for the selected route query."""
    matches = find_trains_between_stations(schedule, start_station, end_station)
    summary = {
        "matches_found": int(len(matches)),
        "first_train": int(matches["Train_No"].iloc[0]) if not matches.empty else None,
        "first_route": matches["Route_Sequence"].iloc[0] if not matches.empty else None,
    }
    return summary


def build_route_table_html(rows: list[dict[str, object]]) -> str:
    """Render a basic HTML table for route matches."""
    if not rows:
        return "<p>No route matches found.</p>"

    headers = ["Train_No", "Route_Sequence", "Departure_Time", "Arrival_Time"]
    table_rows = []
    for row in rows:
        values = [html.escape(str(row.get(column, ""))) for column in headers]
        table_rows.append("<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>".format(*values))
    header_html = "".join(f"<th>{html.escape(header)}</th>" for header in headers)
    return (
        "<table border='1' cellpadding='6' cellspacing='0'>"
        f"<thead><tr>{header_html}</tr></thead>"
        f"<tbody>{''.join(table_rows)}</tbody>"
        "</table>"
    )


def render_dashboard_html(
    start_station: str = "",
    end_station: str = "",
    rows: list[dict[str, object]] | None = None,
    suggestions: list[str] | None = None,
    view: str = "routes",
    analytics: dict[str, object] | None = None,
) -> str:
    """Generate the route enquiry or schedule analytics dashboard view."""
    rows = rows or []
    suggestions = suggestions or []
    is_analytics = view == "analytics" and analytics is not None
    suggestion_html = ""
    if suggestions:
        option_html = "".join(
            f"<option value='{html.escape(suggestion)}'></option>" for suggestion in suggestions
        )
        suggestion_html = f"<datalist id='station-suggestions'>{option_html}</datalist>"

    station_form = f"""
    <form method='GET' class='route-form'>
      <div class='field'>
        <label for='start'>Start station:</label>
        <input id='start' list='station-suggestions' type='text' name='start' value='{html.escape(start_station)}'>
      </div>
      <div class='field'>
        <label for='end'>End station:</label>
        <input id='end' list='station-suggestions' type='text' name='end' value='{html.escape(end_station)}'>
      </div>
      <button type='submit'>Search</button>
    </form>
    {suggestion_html}
    """
    table_html = build_route_table_html(rows)
    summary = ""
    if start_station and end_station:
        summary = f"<p class='summary'>Showing results for <strong>{html.escape(start_station)}</strong> to <strong>{html.escape(end_station)}</strong>.</p>"
    nav_html = """
      <nav class='nav' aria-label='Dashboard views'>
        <a href='/?view=routes'>Route search</a>
        <a href='/?view=analytics'>Schedule analytics</a>
      </nav>
    """
    if is_analytics:
        route_counts = analytics["route_counts"]
        top_stations = analytics["top_stations"]
        max_frequency = max((station["frequency"] for station in top_stations), default=1)
        category_rows = "".join(
            f"<div class='metric-row'><span>{name}</span><div class='track'><span class='fill {name.lower()}' style='width:{int(route_counts[name]) / max(int(analytics['route_count']), 1) * 100:.1f}%'></span></div><strong>{int(route_counts[name]):,}</strong></div>"
            for name in ("Short", "Medium", "Long")
        )
        station_rows = "".join(
            f"<div class='station-row'><div class='station-name'><strong>{html.escape(station['name'])}</strong><span>{html.escape(station['code'])}</span></div><div class='track'><span class='fill station' style='width:{station['frequency'] / max_frequency * 100:.1f}%'></span></div><strong>{station['frequency']:,}</strong></div>"
            for station in top_stations
        ) or "<p>No station frequency data available.</p>"
        page_title = "Train Schedule Analytics"
        content = f"""
          <section class='metrics' aria-label='Schedule overview'>
            <article><span>Train routes</span><strong>{int(analytics['route_count']):,}</strong></article>
            <article><span>Stations</span><strong>{int(analytics['station_count']):,}</strong></article>
            <article><span>Schedule records</span><strong>{int(analytics['schedule_rows']):,}</strong></article>
          </section>
          <section class='analysis-grid'>
            <div class='analysis-panel'><h2>Route length mix</h2><p>Routes grouped into relative distance thirds.</p>{category_rows}</div>
            <div class='analysis-panel'><h2>Busiest stations</h2><p>Distinct trains recorded at each station.</p>{station_rows}</div>
          </section>
          <p class='data-note'>Schedule-derived analysis; this is not live railway information.</p>
        """
    else:
        page_title = "Train Route Dashboard"
        content = f"{station_form}{summary}{table_html}"
    return f"""
    <html>
      <head>
        <meta name='viewport' content='width=device-width, initial-scale=1'>
        <title>{page_title}</title>
        <style>
          body {{
            font-family: Arial, sans-serif;
            background: #f4f7fb;
            margin: 0;
            padding: 32px;
            color: #1b2733;
          }}
          .container {{
            max-width: 1100px;
            margin: 0 auto;
            background: white;
            border-radius: 16px;
            padding: 24px 28px;
            box-shadow: 0 10px 25px rgba(15, 23, 42, 0.08);
          }}
          h1 {{
            margin-bottom: 16px;
            color: #103d67;
          }}
          .route-form {{
            display: flex;
            gap: 16px;
            flex-wrap: wrap;
            align-items: end;
            margin-bottom: 18px;
          }}
          .field {{
            display: flex;
            flex-direction: column;
            gap: 6px;
            min-width: 220px;
          }}
          input {{
            padding: 10px 12px;
            border: 1px solid #c9d7ea;
            border-radius: 8px;
            font-size: 1rem;
          }}
          button {{
            padding: 10px 16px;
            background: #1f6feb;
            color: white;
            border: none;
            border-radius: 8px;
            font-weight: 600;
            cursor: pointer;
          }}
          .summary {{
            font-size: 1.05rem;
            margin: 12px 0 18px;
          }}
          table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 12px;
          }}
          th, td {{
            padding: 10px 12px;
            text-align: left;
            border-bottom: 1px solid #dfe8f3;
            vertical-align: top;
          }}
          th {{
            background: #edf4ff;
          }}
          .nav {{ display: flex; gap: 8px; border-bottom: 1px solid #dfe8f3; margin-bottom: 24px; }}
          .nav a {{ color: #31536e; padding: 10px 12px; text-decoration: none; font-weight: 600; }}
          .nav a:hover {{ color: #147d78; }}
          .metrics {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; margin: 18px 0 24px; }}
          .metrics article {{ border-left: 4px solid #147d78; background: #f3f8f6; padding: 14px 16px; }}
          .metrics article span, .metrics article strong {{ display: block; }}
          .metrics article span {{ color: #526574; font-size: .9rem; }}
          .metrics article strong {{ color: #183c48; font-size: 1.7rem; margin-top: 5px; }}
          .analysis-grid {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 28px; }}
          .analysis-panel h2 {{ margin: 0 0 6px; font-size: 1.15rem; }}
          .analysis-panel > p {{ color: #60717c; margin: 0 0 18px; font-size: .9rem; }}
          .metric-row, .station-row {{ display: grid; grid-template-columns: 78px minmax(60px, 1fr) 55px; gap: 10px; align-items: center; margin: 15px 0; }}
          .station-row {{ grid-template-columns: minmax(105px, 1fr) minmax(60px, 1.4fr) 55px; }}
          .station-name span {{ display: block; color: #60717c; font-size: .8rem; }}
          .track {{ height: 12px; background: #e7eeed; overflow: hidden; }}
          .fill {{ display: block; height: 100%; background: #147d78; }}
          .fill.short {{ background: #4a8f69; }} .fill.medium {{ background: #d49b36; }} .fill.long {{ background: #d56854; }}
          .metric-row > strong, .station-row > strong {{ text-align: right; }}
          .data-note {{ color: #60717c; font-size: .85rem; margin-top: 28px; }}
          @media (max-width: 700px) {{ body {{ padding: 16px; }} .container {{ padding: 20px 16px; }} .metrics {{ grid-template-columns: 1fr; gap: 8px; }} .analysis-grid {{ grid-template-columns: 1fr; gap: 22px; }} }}
        </style>
      </head>
      <body>
        <div class="container">
          <h1>{page_title}</h1>
          {nav_html}
          {content}
        </div>
      </body>
    </html>
    """


class RouteQueryHandler(BaseHTTPRequestHandler):
    """Handle GET requests to the dashboard and filter route results."""

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)
        start_station = (query.get("start", [""])[0]).strip()
        end_station = (query.get("end", [""])[0]).strip()
        view = query.get("view", ["routes"])[0]

        rows: list[dict[str, object]] = []
        suggestions: list[str] = []
        analytics: dict[str, object] | None = None
        data_path = DEFAULT_DATA if DEFAULT_DATA.exists() else PROJECT_ROOT / "data" / "raw" / "Dataset1.csv"
        if data_path.exists():
            schedule = pd.read_csv(data_path)
            suggestions = build_station_suggestion_list(schedule)
            if view == "analytics":
                analytics = build_dashboard_analytics(schedule)
            elif start_station and end_station:
                matches = find_trains_between_stations(schedule, start_station, end_station, limit=5)
                rows = [
                    {
                        "Train_No": int(row.Train_No),
                        "Route_Sequence": row.Route_Sequence,
                        "Departure_Time": row.Departure_Time,
                        "Arrival_Time": row.Arrival_Time,
                    }
                    for row in matches.itertuples(index=False)
                ]

        html_page = render_dashboard_html(
            start_station,
            end_station,
            rows,
            suggestions=suggestions,
            view=view,
            analytics=analytics,
        )
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(html_page.encode("utf-8"))))
        self.end_headers()
        self.wfile.write(html_page.encode("utf-8"))

    def log_message(self, format: str, *args) -> None:
        return


def run_dashboard(host: str = "127.0.0.1", port: int = 8002) -> None:
    """Start the local dashboard server."""
    server = ThreadingHTTPServer((host, port), RouteQueryHandler)
    print(f"Serving dashboard at http://{host}:{port}")
    server.serve_forever()


def main() -> None:
    run_dashboard()


if __name__ == "__main__":
    main()
