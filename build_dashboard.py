"""Generates site/index.html — the LEGO Intelligence Agent dashboard — from
the three data/*.json files that the scraper agents maintain.

Run standalone (`python3 build_dashboard.py`) to re-render from whatever is
currently in data/, or via run_all.py which runs the three scrapers first.
The output is a single self-contained static HTML file (fonts embedded,
no external requests) meant to be served by serve_dashboard.py so the
browser tab can auto-reload and pick up each regeneration.
"""

from __future__ import annotations

import html
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

from lego_common import DATA_DIR, load_json, theme_group_key

ROOT = Path(__file__).resolve().parent
SITE_DIR = ROOT / "site"
SITE_DIR.mkdir(exist_ok=True)
FONTS_CSS = (ROOT / "assets" / "embedded_fonts.css").read_text(encoding="utf-8")

RETIRING_PATH = DATA_DIR / "retiring_sets.json"
CALENDAR_PATH = DATA_DIR / "release_calendar.json"
GWP_PATH = DATA_DIR / "gwp.json"
BDP_PATH = DATA_DIR / "bdp_finalists.json"
BDP_SERIES_PATH = DATA_DIR / "bdp_series.json"
BDP_ZIP_MANIFEST_PATH = DATA_DIR / "bdp_zip_manifest.json"
IMAGE_ZIP_MANIFEST_PATH = DATA_DIR / "image_zip_manifest.json"
RETIRING_SEASON_ZIP_MANIFEST_PATH = DATA_DIR / "retiring_season_zip_manifest.json"
RETIRING_SET_ZIP_MANIFEST_PATH = DATA_DIR / "retiring_set_zip_manifest.json"
RETIRING_THEME_ZIP_MANIFEST_PATH = DATA_DIR / "retiring_theme_zip_manifest.json"

REFRESH_MINUTES = 30
DAILY_RUN_TIMES = ((6, 0), (18, 0))
URGENT_DAYS = 60
SOON_DAYS = 180


def esc(value) -> str:
    return html.escape(str(value)) if value is not None else ""


def next_run_after(now: datetime) -> datetime:
    candidates = []
    for h, m in DAILY_RUN_TIMES:
        candidate = now.replace(hour=h, minute=m, second=0, microsecond=0)
        if candidate <= now:
            candidate += timedelta(days=1)
        candidates.append(candidate)
    return min(candidates)


def month_label(month_key: str) -> tuple[str, str]:
    if month_key == "TBA":
        return "DATE", "TBA"
    d = datetime.strptime(month_key, "%Y-%m")
    return d.strftime("%B").upper(), d.strftime("%Y")


def days_between(d1: date, d2: date) -> int:
    return (d2 - d1).days


# ---------------------------------------------------------------- calendar --

def render_calendar(calendar: dict, today: date) -> tuple[str, str]:
    months = calendar.get("months", {})
    total = sum(len(v) for v in months.values())
    zip_manifest = load_json(IMAGE_ZIP_MANIFEST_PATH, {})

    next_entry = None
    next_days = None
    for month_key in sorted(k for k in months if k != "TBA"):
        for entry in months[month_key]:
            if entry.get("launch_date"):
                d = datetime.strptime(entry["launch_date"], "%Y-%m-%d").date()
                if d >= today:
                    next_entry, next_days = entry, days_between(today, d)
                    break
        if next_entry:
            break

    stat = f"{total} set{'s' if total != 1 else ''} tracked"
    if next_entry:
        stat += f" &middot; next in {next_days} day{'s' if next_days != 1 else ''}"

    if not months:
        body = '<p class="empty">No dated upcoming sets yet. LEGO.com\'s &ldquo;Coming soon&rdquo; listing is currently empty or unreachable &mdash; check back after the next scheduled run.</p>'
        return stat, body

    ordered_keys = sorted(k for k in months if k != "TBA") + (["TBA"] if "TBA" in months else [])
    rows = []
    for month_key in ordered_keys:
        # Grouped by theme so each theme's sets sit together.
        entries = sorted(months[month_key], key=theme_group_key)
        name, year = month_label(month_key)
        cards = []
        for e in entries:
            launch = e.get("launch_date")
            day_label = datetime.strptime(launch, "%Y-%m-%d").strftime("%b %-d").upper() if launch else "TBA"
            if launch and e.get("launch_date_unconfirmed"):
                day_label += " (EST.)"
            theme = esc(e.get("theme") or "Uncategorized")
            pieces = e.get("pieces")
            piece_badge = (
                f'<div class="badge-circle"><span class="n">{pieces:,}</span><span class="u">PC</span></div>'
                if pieces else ""
            )
            image = e.get("image")
            image_html = (
                f'<img class="cal-card-img" src="{esc(image)}" alt="" loading="lazy" onerror="this.replaceWith(Object.assign(document.createElement(\'div\'),{{className:\'cal-card-img cal-card-img-empty\'}}))">'
                if image else '<div class="cal-card-img cal-card-img-empty"></div>'
            )
            insiders_badge = ""
            if e.get("insiders_early_access"):
                insiders_label = esc(e.get("insiders_early_access_text") or "Insiders early access")
                insiders_badge = f'<div class="insiders-badge"><span class="star">&#9733;</span><span>{insiders_label}</span></div>'
            cards.append(f'''
              <a class="cal-card" href="{esc(e.get("url", "#"))}" target="_blank" rel="noopener">
                {image_html}
                <div class="cal-card-top">
                  <span class="cal-card-date">{esc(day_label)}</span>
                  <span class="theme-tag">{theme}</span>
                </div>
                <div class="cal-card-name">{esc(e.get("name"))}</div>
                {insiders_badge}
                <div class="cal-card-bottom">
                  {piece_badge}
                  <span class="cal-card-price">{esc(e.get("price") or "&mdash;")}</span>
                </div>
              </a>''')

        zip_info = zip_manifest.get(month_key)
        download_button = (
            f'<a class="cal-month-download" href="{esc(zip_info["file"])}" download>'
            f'<span class="label">&#8681; Download images</span>'
            f'<span class="n">{zip_info["images"]} photo{"s" if zip_info["images"] != 1 else ""} '
            f'&middot; {zip_info["sets"]} set{"s" if zip_info["sets"] != 1 else ""}</span></a>'
            if zip_info else ""
        )

        rows.append(f'''
          <div class="cal-month">
            <div class="cal-month-label">
              <div class="cal-m">{name}</div>
              <div class="cal-y">{year}</div>
              <div class="cal-count">{len(entries)} SET{"S" if len(entries) != 1 else ""}</div>
              {download_button}
            </div>
            <div class="cal-cards">{"".join(cards)}</div>
          </div>''')

    return stat, "".join(rows)


# ------------------------------------------------------------------------ bdp --

BDP_PHASE_LABEL = {
    "INTAKE": "Intake",
    "CROWDSOURCING": "Crowdsourcing",
    "CROWD_VALIDATION": "Validation",
    "VALIDATION": "Validation",
    "POST_VALIDATION": "Validation",
    "REVIEW": "In review",
    "DESIGNS_ANNOUNCED": "Designs announced",
    "REFINING": "Refining",
    "CROWDFUNDING_ANNOUNCEMENT": "Crowdfunding soon",
    "CROWDFUNDING": "Crowdfunding",
    "PRODUCTION": "In production",
}


def render_bdp(bdp: dict, series_info: dict, today: date) -> tuple[str, str]:
    zip_manifest = load_json(BDP_ZIP_MANIFEST_PATH, {})
    entries = list(bdp.values())
    series_count = len({e["series_name"] for e in entries}) or len(series_info)
    stat = f"{len(entries)} finalist{'s' if len(entries) != 1 else ''} across {series_count} series"

    if not entries and not series_info:
        return stat, '<p class="empty">No active BrickLink Designer Program finalists right now.</p>'

    by_series: dict[str, list[dict]] = {}
    for e in entries:
        by_series.setdefault(e["series_name"], []).append(e)

    # Every active series gets a group, even ones with zero finalists yet
    # (e.g. a not-yet-opened series still in INTAKE) — series_info covers
    # all of them; by_series only covers ones with finalists announced.
    all_series_names = set(series_info.keys()) | set(by_series.keys())
    # Soonest-to-buy first, by the series' own numeric id ascending — a
    # lower id launched earlier and is further along its ~2-year pipeline,
    # so it reaches crowdfunding/production sooner than a higher-numbered
    # series. (Sorting by name/url text instead put "Series 9" after
    # "Series 11" — lexicographic, wrong — on top of getting the order
    # backwards.)
    ordered_series = sorted(
        all_series_names,
        key=lambda name: series_info.get(name, {}).get("id") if series_info.get(name, {}).get("id") is not None else float("inf"),
    )

    groups = []
    for series_name in ordered_series:
        info = series_info.get(series_name, {})
        series_entries = sorted(by_series.get(series_name, []), key=lambda e: e.get("name") or "")

        phase = info.get("phase") or (series_entries[0].get("series_phase") if series_entries else None)
        phase_label = BDP_PHASE_LABEL.get(phase, phase or "")
        series_url = info.get("url") or (series_entries[0].get("series_url") if series_entries else "#")

        milestone_html = ""
        milestone_at = info.get("next_milestone_at")
        if milestone_at:
            d = datetime.fromisoformat(milestone_at)
            days_left = days_between(today, d.date())
            urgency_class = "urgent" if days_left <= 7 else ("soon" if days_left <= 30 else "neutral")
            when = d.strftime("%b %-d, %Y, %-I:%M %p")
            milestone_html = (
                f'<span class="date-pill {urgency_class} mono bdp-milestone" '
                f'title="{esc(info.get("next_milestone_label"))}">{esc(info.get("next_milestone_label"))} &middot; {esc(when)}</span>'
            )
        elif phase == "PRODUCTION" and info.get("production_start_at"):
            d = datetime.fromisoformat(info["production_start_at"])
            milestone_html = f'<span class="date-pill neutral mono bdp-milestone">In production since {esc(d.strftime("%b %-d, %Y"))}</span>'

        cards = []
        for e in series_entries:
            image = e.get("image")
            image_html = (
                f'<img class="bdp-card-img" src="{esc(image)}" alt="" loading="lazy" onerror="this.replaceWith(Object.assign(document.createElement(\'div\'),{{className:\'bdp-card-img bdp-card-img-empty\'}}))">'
                if image else '<div class="bdp-card-img bdp-card-img-empty"></div>'
            )
            pieces = e.get("pieces")
            piece_badge = (
                f'<div class="badge-circle"><span class="n">{pieces:,}</span><span class="u">PC</span></div>'
                if pieces else ""
            )
            minifigs = e.get("minifigures")
            minifig_label = f"{minifigs} minifig{'s' if minifigs != 1 else ''}" if minifigs else ""

            cards.append(f'''
              <a class="bdp-card" href="{esc(series_url or '#')}" target="_blank" rel="noopener">
                {image_html}
                <div class="bdp-card-name">{esc(e.get("name"))}</div>
                <div class="bdp-card-bottom">
                  {piece_badge}
                  <span class="bdp-card-minifigs">{esc(minifig_label)}</span>
                </div>
              </a>''')

        zip_info = zip_manifest.get(series_name)
        download_button = (
            f'<a class="cal-month-download gold" href="{esc(zip_info["file"])}" download>'
            f'<span class="label">&#8681; Download images</span>'
            f'<span class="n">{zip_info["images"]} photo{"s" if zip_info["images"] != 1 else ""} '
            f'&middot; {zip_info["sets"]} design{"s" if zip_info["sets"] != 1 else ""}</span></a>'
            if zip_info else ""
        )

        cards_html = (
            f'<div class="bdp-cards">{"".join(cards)}</div>' if cards
            else '<p class="bdp-empty">No finalists announced yet.</p>'
        )
        count_label = f'{len(series_entries)} FINALIST{"S" if len(series_entries) != 1 else ""}' if series_entries else "AWAITING FINALISTS"

        groups.append(f'''
          <div class="bdp-series">
            <div class="bdp-series-label">
              <div class="bdp-series-name">{esc(series_name)}</div>
              <span class="theme-tag bdp-phase">{esc(phase_label)}</span>
              <div class="bdp-series-count">{count_label}</div>
              {milestone_html}
              {download_button}
            </div>
            {cards_html}
          </div>''')

    return stat, "".join(groups)


# ------------------------------------------------------------------ retiring --

MONTH_NAMES = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def render_retiring(retiring: dict, today: date) -> tuple[str, str, str, str]:
    entries = list(retiring.values())
    total_tracked = len(entries)
    confirmed = sum(1 for v in entries if v.get("brickfanatics_confirmed"))

    stat = f"{total_tracked} tracked &middot; {confirmed} confirmed by Brick Tap + Brick Fanatics"

    if not entries:
        return stat, '<p class="empty">No retiring sets tracked right now.</p>', "", ""

    season_zips = load_json(RETIRING_SEASON_ZIP_MANIFEST_PATH, {})
    set_zips = load_json(RETIRING_SET_ZIP_MANIFEST_PATH, {})
    theme_zips = load_json(RETIRING_THEME_ZIP_MANIFEST_PATH, {})

    def sort_key(v):
        d = v.get("retirement_date")
        return (d is None, d or "", v["name"])

    ordered = sorted(entries, key=sort_key)

    # Real retirement dates cluster into a handful of actual year-month
    # waves (mostly a mid-year and an end-of-year batch per year) rather
    # than spreading evenly — a plain year range or a generic 1-12 month
    # picker would offer dozens of dead combinations. Building the
    # dropdown from what's actually in the data keeps every option live.
    yearmonth_counts = Counter(v["retirement_date"][:7] for v in ordered if v.get("retirement_date"))
    yearmonth_options = ['<option value="">All dates</option>']
    for ym in sorted(yearmonth_counts):
        yr, mo = ym.split("-")
        count = yearmonth_counts[ym]
        label = f"{MONTH_NAMES[int(mo) - 1]} {yr} ({count})"
        yearmonth_options.append(f'<option value="{ym}">{esc(label)}</option>')
    yearmonth_options_html = "".join(yearmonth_options)

    # Themes, unlike retirement dates, don't cluster into a handful of
    # values — 44 at last count — so this is a plain "choose one, then hit
    # download" picker rather than also driving the table filter the way
    # the retirement-date dropdown does.
    theme_counts = Counter(v.get("theme") for v in ordered if v.get("theme"))
    theme_download_options = ['<option value="">Choose a theme&hellip;</option>']
    for theme_name in sorted(theme_counts):
        zip_info = theme_zips.get(theme_name)
        if not zip_info:
            continue
        label = f"{theme_name} ({theme_counts[theme_name]})"
        theme_download_options.append(f'<option value="{esc(zip_info["file"])}">{esc(label)}</option>')
    theme_download_options_html = "".join(theme_download_options)

    def yearmonth_of(v) -> str:
        d = v.get("retirement_date")
        return d[:7] if d else "Unknown"

    group_counts = Counter(yearmonth_of(v) for v in ordered)

    rows = []
    current_group = None
    for v in ordered:
        group = yearmonth_of(v)
        if group != current_group:
            current_group = group
            count = group_counts[group]
            if group == "Unknown":
                group_label = f"Date unknown &middot; {count} set{'s' if count != 1 else ''}"
            else:
                yr, mo = group.split("-")
                group_label = f"{MONTH_NAMES[int(mo) - 1]} {yr} &middot; {count} set{'s' if count != 1 else ''}"

            zip_info = season_zips.get(group)
            download_html = (
                f'<a class="year-divider-download" href="{esc(zip_info["file"])}" download>'
                f'&#8681; Download images <span class="n">({zip_info["sets"]})</span></a>'
                if zip_info else ""
            )

            # Groups only make sense in this default date order —
            # sortTable() drops them the moment a column click reorders
            # rows any other way, rather than leave them stranded (or
            # crash: a divider has one colspan <td>, not one per real
            # column, so indexing into it like a data row would throw).
            rows.append(
                f'<tr class="year-divider"><td colspan="10">'
                f'<div class="year-divider-row"><span class="year-divider-label">{group_label}</span>{download_html}</div>'
                f'</td></tr>'
            )

        d_raw = v.get("retirement_date")
        urgency_class = "neutral"
        date_label = v.get("retirement_date_raw") or "unknown"
        yearmonth = ""
        if d_raw:
            d = datetime.strptime(d_raw, "%Y-%m-%d").date()
            delta = days_between(today, d)
            if delta <= URGENT_DAYS:
                urgency_class = "urgent"
            elif delta <= SOON_DAYS:
                urgency_class = "soon"
            date_label = d.strftime("%b %-d, %Y")
            yearmonth = d_raw[:7]

        confirmed_flag = bool(v.get("brickfanatics_confirmed"))
        sources_count = 2 if confirmed_flag else 1
        source_label = "Brick Tap + Brick Fanatics" if confirmed_flag else "Brick Tap"

        retiring_sort = delta if d_raw else 999999

        price_raw = v.get("price")
        price_value = None
        if price_raw:
            try:
                price_value = float(price_raw.replace("$", "").replace(",", ""))
            except ValueError:
                price_value = None
        original_raw = v.get("original_price") if not price_raw else None
        if original_raw:
            # No current LEGO.com price (sold out / pulled) — fall back to the
            # original retail price from Brickset, flagged so it isn't mistaken
            # for a live price.
            try:
                price_value = float(original_raw.replace("$", "").replace(",", ""))
            except ValueError:
                price_value = None
        price_sort = price_value if price_value is not None else 999999
        if price_raw:
            price_label = esc(price_raw)
        elif original_raw:
            price_label = f'{esc(original_raw)} <span style="opacity:.6" title="Original retail price (Brickset) — no longer listed on LEGO.com">orig.</span>'
        else:
            price_label = "&mdash;"

        pieces = v.get("pieces")
        pieces_sort = pieces if pieces is not None else 999999
        pieces_label = f"{pieces:,}" if pieces is not None else "&mdash;"

        released_year = v.get("released_year")
        if released_year:
            released_sort = released_year
            released_label = str(released_year)
            if d_raw:
                shelf_years = int(d_raw[:4]) - released_year
                if shelf_years >= 0:
                    released_label += f' <span style="opacity:.6" title="Approximate: release year to retirement year">&middot; ~{shelf_years} yr{"" if shelf_years == 1 else "s"}</span>'
        else:
            released_sort = 0
            released_label = "&mdash;"

        notes = v.get("notes")
        notes_badge = f'<span class="theme-tag exclusive" title="{esc(notes)}">{esc(notes)}</span>' if notes else ""

        image = v.get("image")
        image_html = (
            f'<img class="row-thumb" src="{esc(image)}" alt="" loading="lazy" onerror="this.replaceWith(Object.assign(document.createElement(\'div\'),{{className:\'row-thumb row-thumb-empty\'}}))">'
            if image else '<div class="row-thumb row-thumb-empty"></div>'
        )

        set_zip = set_zips.get(v.get("set_num"))
        download_html = (
            f'<a class="row-download" href="{esc(set_zip["file"])}" download title="Download image">&#8681;</a>'
            if set_zip else ""
        )

        rows.append(f'''
          <tr>
            <td class="thumb-cell">{image_html}</td>
            <td class="mono" data-sort="{esc(v.get("set_num"))}">{esc(v.get("set_num"))}</td>
            <td data-sort="{esc((v.get("name") or "").lower())}"><a class="row-link" href="{esc(v.get("url", "#"))}" target="_blank" rel="noopener">{esc(v.get("name"))}</a> {notes_badge}</td>
            <td data-sort="{esc((v.get("theme") or "").lower())}"><span class="theme-tag">{esc(v.get("theme"))}</span></td>
            <td class="mono" data-sort="{pieces_sort}">{pieces_label}</td>
            <td class="mono" data-sort="{price_sort}">{price_label}</td>
            <td data-sort="{retiring_sort}" data-yearmonth="{yearmonth}"><span class="date-pill {urgency_class} mono">{esc(date_label)}</span></td>
            <td class="mono" data-sort="{released_sort}">{released_label}</td>
            <td class="mono confirm" data-sort="{sources_count}">{esc(source_label)}</td>
            <td class="thumb-cell">{download_html}</td>
          </tr>''')

    table = f'''
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th></th>
              <th onclick="sortTable(1,this)">Set</th>
              <th onclick="sortTable(2,this)">Name</th>
              <th onclick="sortTable(3,this)">Theme</th>
              <th onclick="sortTable(4,this)">Pieces</th>
              <th onclick="sortTable(5,this)">Price</th>
              <th onclick="sortTable(6,this)" data-dir="asc" class="sorted">Retiring</th>
              <th onclick="sortTable(7,this)" title="Original release year, and roughly how many years on shelves before retiring">Released</th>
              <th onclick="sortTable(8,this)" title="Which source(s) confirm this set is retiring">Source</th>
              <th title="Download this set's image"></th>
            </tr>
          </thead>
          <tbody>{"".join(rows)}</tbody>
        </table>
      </div>'''

    return stat, table, yearmonth_options_html, theme_download_options_html


# ------------------------------------------------------------------------ gwp --

def render_gwp(gwp: dict, today: date) -> tuple[str, str]:
    stat = f"{len(gwp)} active"

    if not gwp:
        return stat, '<p class="empty">No gift-with-purchase promotions currently active.</p>'

    def sort_key(g):
        d = g.get("end_date")
        return (d is None, d or "", g["name"])

    ordered = sorted(gwp.values(), key=sort_key)

    cards = []
    for g in ordered:
        end_date = g.get("end_date")
        days_left = None
        end_label = "ends date unknown"
        if end_date:
            d = datetime.strptime(end_date, "%Y-%m-%d").date()
            days_left = days_between(today, d)
            end_label = f"ends {d.strftime('%b %-d')}" if days_left > 0 else "ends today"

        urgency_class = "neutral"
        if days_left is not None:
            urgency_class = "urgent" if days_left <= 3 else ("soon" if days_left <= 14 else "neutral")

        insiders_badge = '<span class="theme-tag insiders">INSIDERS ONLY</span>' if g.get("insiders_only") else ""
        image = g.get("image")
        image_html = (
            f'<img class="gwp-img" src="{esc(image)}" alt="" loading="lazy" onerror="this.replaceWith(Object.assign(document.createElement(\'div\'),{{className:\'gwp-img gwp-img-empty\'}}))">'
            if image else '<div class="gwp-img gwp-img-empty"></div>'
        )

        cards.append(f'''
          <a class="gwp-card" href="{esc(g.get("url", "#"))}" target="_blank" rel="noopener">
            {image_html}
            <div class="gwp-card-body">
              <div class="gwp-card-top">
                <span class="date-pill {urgency_class} mono">{esc(end_label)}</span>
                {insiders_badge}
              </div>
              <div class="gwp-card-name">{esc(g.get("name"))}</div>
              <div class="gwp-card-qualify">{esc(g.get("qualifying_text"))}</div>
            </div>
          </a>''')

    return stat, f'<div class="gwp-cards">{"".join(cards)}</div>'


def render_future_gwp(calendar: dict) -> tuple[int, str]:
    """LEGO occasionally reveals a flagship set's GWP well ahead of launch
    (see extract_future_gwp() in lego_release_calendar_agent.py for how
    that's detected) — surfaced here as a distinct "announced" section
    below the currently-active promos, sourced from the same calendar
    entries the Release calendar panel uses rather than a separate
    scrape."""
    entries = [
        e for month_entries in calendar.get("months", {}).values()
        for e in month_entries if e.get("future_gwp")
    ]
    if not entries:
        return 0, ""

    entries.sort(key=lambda e: e.get("launch_date") or "")

    cards = []
    for e in entries:
        g = e["future_gwp"]
        # Deliberately NOT falling back to the anchor set's own image (e's
        # "image" field) — that would show the purchased set's photo under
        # a card about the free gift, which is a different product
        # entirely and actively misleading (confirmed wrong in testing).
        # The image used here is LEGO's own wide marketing banner for the
        # reveal, not a square product photo (there usually isn't one yet
        # this far ahead of launch) — a dedicated wide layout instead of
        # the standard square .gwp-img box, cropped to its left side where
        # the gift itself is pictured (confirmed by eye).
        image = g.get("image")
        image_html = (
            f'<img class="gwp-future-img" src="{esc(image)}" alt="" loading="lazy" onerror="this.style.display=\'none\'">'
            if image else ""
        )

        cards.append(f'''
          <a class="gwp-card gwp-card-future" href="{esc(e.get("url", "#"))}" target="_blank" rel="noopener">
            {image_html}
            <div class="gwp-card-body">
              <div class="gwp-card-top">
                <span class="date-pill neutral mono">{esc(g.get("date_range") or "date TBA")}</span>
                <span class="theme-tag announced">ANNOUNCED</span>
              </div>
              <div class="gwp-card-name">{esc(g.get("name"))}</div>
              <div class="gwp-card-qualify">{esc(g.get("text"))}</div>
            </div>
          </a>''')

    return len(entries), f'<div class="gwp-cards">{"".join(cards)}</div>'


# ------------------------------------------------------------------ template --

PAGE_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>LEGO Intelligence Agent</title>
<style>
{fonts_css}

:root {{
  --paper: #F3EEE2;
  --paper-2: #FFFFFF;
  --ink: #1A1710;
  --ink-muted: #6B6457;
  --ink-faint: #A39C8A;
  --line: #DDD5C1;
  --blue: #0055BF;
  --blue-soft: #DCE7F7;
  --gold: #A9740A;
  --gold-fill: #F2B400;
  --gold-soft: #FBEFD2;
  --red: #C91A09;
  --red-soft: #FAE1DC;
  --green: #237A3F;
  --green-soft: #DEEFE1;
  --shadow: 0 1px 0 rgba(26,23,16,0.05);
  /* Deliberately NOT theme-dependent: LEGO's product photography is shot
     on white, so pinning every product-image container to white keeps
     them looking consistent with each other regardless of each image's
     own transparency/aspect ratio, in both light and dark mode. */
  --img-bg: #FFFFFF;
}}

@media (prefers-color-scheme: dark) {{
  :root:not([data-theme="light"]) {{
    --paper: #17140F;
    --paper-2: #211D16;
    --ink: #F2ECDE;
    --ink-muted: #B0A891;
    --ink-faint: #756D59;
    --line: #3A3527;
    --blue: #6FA1FF;
    --blue-soft: #1C2A40;
    --gold: #F2B400;
    --gold-fill: #F2B400;
    --gold-soft: #3A2E10;
    --red: #FF6A55;
    --red-soft: #3A1A14;
    --green: #4CBE73;
    --green-soft: #17301F;
    --shadow: 0 1px 0 rgba(0,0,0,0.4);
  }}
}}
:root[data-theme="dark"] {{
  --paper: #17140F;
  --paper-2: #211D16;
  --ink: #F2ECDE;
  --ink-muted: #B0A891;
  --ink-faint: #756D59;
  --line: #3A3527;
  --blue: #6FA1FF;
  --blue-soft: #1C2A40;
  --gold: #F2B400;
  --gold-fill: #F2B400;
  --gold-soft: #3A2E10;
  --red: #FF6A55;
  --red-soft: #3A1A14;
  --green: #4CBE73;
  --green-soft: #17301F;
  --shadow: 0 1px 0 rgba(0,0,0,0.4);
}}

* {{ box-sizing: border-box; }}

body {{
  margin: 0;
  background-color: var(--paper);
  background-image:
    linear-gradient(var(--line) 1px, transparent 1px),
    linear-gradient(90deg, var(--line) 1px, transparent 1px);
  background-size: 28px 28px;
  background-attachment: fixed;
  color: var(--ink);
  font-family: 'Plex Sans Var', -apple-system, sans-serif;
  -webkit-font-smoothing: antialiased;
}}

.display {{ font-family: 'Rubik Var', -apple-system, sans-serif; }}
.mono {{ font-family: 'Plex Mono', ui-monospace, monospace; font-variant-numeric: tabular-nums; }}

a {{ color: inherit; }}

/* ---- status bar ---- */
.statusbar {{
  position: sticky;
  top: 0;
  z-index: 20;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
  padding: 10px 20px;
  background: var(--paper-2);
  border-bottom: 2px solid var(--ink);
  font-size: 12px;
}}

.wordmark {{
  font-family: 'Rubik Var', sans-serif;
  font-weight: 900;
  letter-spacing: 0.02em;
  font-size: 14px;
}}
.wordmark span {{ color: var(--red); }}

.status-right {{
  display: flex;
  align-items: center;
  gap: 14px;
  color: var(--ink-muted);
}}

.status-right .mono {{ color: var(--ink); }}

button.refresh {{
  font-family: 'Plex Mono', monospace;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.03em;
  text-transform: uppercase;
  background: var(--ink);
  color: var(--paper);
  border: none;
  border-radius: 4px;
  padding: 6px 10px;
  cursor: pointer;
}}
button.refresh:hover {{ opacity: 0.85; }}
button.refresh:focus-visible {{ outline: 2px solid var(--blue); outline-offset: 2px; }}

button.run-now {{
  font-family: 'Plex Mono', monospace;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.03em;
  text-transform: uppercase;
  background: var(--blue);
  color: var(--paper);
  border: none;
  border-radius: 4px;
  padding: 6px 10px;
  cursor: pointer;
  white-space: nowrap;
}}
button.run-now:hover {{ opacity: 0.85; }}
button.run-now:disabled {{ opacity: 0.6; cursor: default; }}
button.run-now:focus-visible {{ outline: 2px solid var(--blue); outline-offset: 2px; }}

.token-modal {{
  display: none;
  position: fixed;
  inset: 0;
  background: rgba(0,0,0,0.5);
  z-index: 100;
  align-items: center;
  justify-content: center;
  padding: 20px;
}}
.token-modal.open {{ display: flex; }}
.token-modal-box {{
  background: var(--paper-2);
  border: 1px solid var(--line);
  border-radius: 10px;
  padding: 24px;
  max-width: 440px;
  width: 100%;
  box-shadow: 0 10px 40px rgba(0,0,0,0.35);
}}
.token-modal-box h3 {{ font-family: 'Rubik Var', sans-serif; font-size: 17px; margin-bottom: 8px; color: var(--ink); }}
.token-modal-box p {{ font-size: 13px; color: var(--ink-muted); line-height: 1.5; margin-bottom: 10px; }}
.token-modal-box ol {{ font-size: 13px; color: var(--ink); line-height: 1.7; margin: 0 0 14px 18px; }}
.token-modal-box a {{ color: var(--blue); }}
.token-modal-box code {{ background: var(--paper); padding: 1px 5px; border-radius: 3px; font-family: 'Plex Mono', monospace; font-size: 12px; }}
#token-input {{
  width: 100%;
  font-family: 'Plex Mono', monospace;
  font-size: 13px;
  padding: 9px 10px;
  border: 1px solid var(--line);
  border-radius: 6px;
  background: var(--paper);
  color: var(--ink);
  margin-bottom: 12px;
  box-sizing: border-box;
}}
.token-modal-actions {{ display: flex; gap: 8px; }}
.token-modal-actions button {{
  font-family: 'Plex Mono', monospace;
  font-size: 12px;
  font-weight: 600;
  padding: 8px 14px;
  border-radius: 5px;
  cursor: pointer;
  border: 1px solid var(--line);
  background: var(--paper);
  color: var(--ink);
}}
.token-modal-actions button:first-child {{ background: var(--blue); color: var(--paper); border: none; }}
.token-status {{ margin-top: 10px; font-size: 12px; color: var(--red); }}

/* ---- shell ---- */
.shell {{
  max-width: 1080px;
  margin: 0 auto;
  padding: 28px 20px 80px;
  display: grid;
  grid-template-columns: 168px 1fr;
  gap: 32px;
}}

nav.chapters {{
  display: flex;
  flex-direction: column;
  gap: 4px;
  position: sticky;
  top: 62px;
  align-self: start;
}}

.chapter-btn {{
  display: flex;
  flex-direction: column;
  gap: 2px;
  text-align: left;
  background: none;
  border: none;
  border-left: 3px solid var(--line);
  padding: 8px 0 8px 14px;
  cursor: pointer;
  font-family: inherit;
  color: var(--ink-muted);
}}

.chapter-btn .num {{
  font-family: 'Plex Mono', monospace;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.06em;
}}

.chapter-btn .name {{
  font-family: 'Rubik Var', sans-serif;
  font-weight: 700;
  font-size: 14.5px;
  color: var(--ink);
}}

.chapter-btn[data-accent="blue"].active {{ border-left-color: var(--blue); }}
.chapter-btn[data-accent="red"].active {{ border-left-color: var(--red); }}
.chapter-btn[data-accent="green"].active {{ border-left-color: var(--green); }}
.chapter-btn[data-accent="gold"].active {{ border-left-color: var(--gold); }}
.chapter-btn[data-accent="blue"].active .num {{ color: var(--blue); }}
.chapter-btn[data-accent="red"].active .num {{ color: var(--red); }}
.chapter-btn[data-accent="green"].active .num {{ color: var(--green); }}
.chapter-btn[data-accent="gold"].active .num {{ color: var(--gold); }}
.chapter-btn:not(.active) {{ opacity: 0.6; }}
.chapter-btn:hover {{ opacity: 1; }}

main {{ min-width: 0; }}

section.panel {{ display: none; }}
section.panel.active {{ display: block; }}

.panel-head {{
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  gap: 16px;
  flex-wrap: wrap;
  border-bottom: 2px solid var(--ink);
  padding-bottom: 14px;
  margin-bottom: 24px;
}}

.panel-head .title-block {{
  display: flex;
  align-items: baseline;
  gap: 12px;
}}

.panel-num {{
  font-family: 'Rubik Var', sans-serif;
  font-weight: 900;
  font-size: 34px;
  line-height: 1;
}}
section.panel[data-accent="blue"] .panel-num {{ color: var(--blue); }}
section.panel[data-accent="red"] .panel-num {{ color: var(--red); }}
section.panel[data-accent="green"] .panel-num {{ color: var(--green); }}
section.panel[data-accent="gold"] .panel-num {{ color: var(--gold); }}

.panel-title h2 {{
  font-family: 'Rubik Var', sans-serif;
  font-weight: 700;
  font-size: 22px;
  margin: 0;
  text-wrap: balance;
}}
.panel-title p {{
  margin: 2px 0 0;
  font-size: 13px;
  color: var(--ink-muted);
}}

.panel-stat {{
  font-family: 'Plex Mono', monospace;
  font-size: 12.5px;
  color: var(--ink-muted);
  text-align: right;
  white-space: nowrap;
}}

.empty {{
  color: var(--ink-muted);
  font-size: 14px;
  padding: 24px 0;
}}

/* ---- search ---- */
.panel-search {{
  margin-bottom: 20px;
}}
.panel-search input {{
  width: 100%;
  max-width: 340px;
  font-family: 'Plex Mono', monospace;
  font-size: 13px;
  background: var(--paper-2);
  border: 2px solid var(--line);
  border-radius: 8px;
  padding: 9px 14px;
  color: var(--ink);
}}
.panel-search input::placeholder {{ color: var(--ink-faint); }}
.panel-search input:focus {{ outline: none; border-color: var(--ink-muted); }}
.panel-search-row {{ display: flex; flex-wrap: wrap; align-items: center; gap: 14px; }}
.panel-search-row input[type="text"] {{ flex: 1 1 260px; }}
.price-filter {{ display: flex; align-items: center; gap: 7px; font-family: 'Plex Mono', monospace; font-size: 12px; color: var(--ink-muted); }}
.price-filter input[type="number"] {{
  width: 76px;
  font-family: 'Plex Mono', monospace;
  font-size: 13px;
  background: var(--paper-2);
  border: 2px solid var(--line);
  border-radius: 8px;
  padding: 9px 10px;
  color: var(--ink);
}}
.price-filter input[type="number"]::placeholder {{ color: var(--ink-faint); }}
.price-filter input[type="number"]:focus {{ outline: none; border-color: var(--ink-muted); }}
.price-filter select {{
  font-family: 'Plex Mono', monospace;
  font-size: 13px;
  background: var(--paper-2);
  border: 2px solid var(--line);
  border-radius: 8px;
  padding: 9px 10px;
  color: var(--ink);
  max-width: 170px;
}}
.price-filter select:focus {{ outline: none; border-color: var(--ink-muted); }}
.no-matches {{
  display: none;
  color: var(--ink-muted);
  font-size: 14px;
  padding: 24px 0;
}}

/* ---- theme tag ---- */
.theme-tag {{
  display: inline-flex;
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.02em;
  padding: 2px 8px;
  border-radius: 100px;
  background: var(--paper);
  border: 1px solid var(--line);
  color: var(--ink-muted);
  white-space: nowrap;
}}

/* ---- calendar ---- */
.cal-month {{ display: grid; grid-template-columns: 90px 1fr; gap: 16px; margin-bottom: 28px; }}
.cal-month-label {{ padding-top: 2px; }}
.cal-m {{ font-family: 'Rubik Var', sans-serif; font-weight: 700; font-size: 13.5px; }}
.cal-y {{ font-family: 'Plex Mono', monospace; font-size: 11px; color: var(--ink-faint); }}
.cal-count {{ margin-top: 6px; font-size: 10px; font-weight: 700; letter-spacing: 0.04em; color: var(--ink-muted); }}
.cal-month-download {{
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 3px;
  margin-top: 12px;
  padding: 7px 9px;
  border-radius: 5px;
  background: var(--blue);
  text-decoration: none;
  line-height: 1.3;
}}
.cal-month-download .label {{
  font-family: 'Plex Mono', monospace;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.02em;
  color: var(--paper);
}}
.cal-month-download .n {{ font-size: 9px; color: var(--paper); opacity: 0.75; }}
.cal-month-download:hover {{ opacity: 0.85; }}
.cal-month-download:focus-visible {{ outline: 2px solid var(--blue); outline-offset: 2px; }}
.cal-month-download.gold {{ background: var(--gold); }}
.cal-month-download.gold:focus-visible {{ outline-color: var(--gold); }}
.cal-month-download.red {{ background: var(--red); }}
.cal-month-download.red:focus-visible {{ outline-color: var(--red); }}

.cal-cards {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 12px; }}

a.cal-card {{
  display: flex;
  flex-direction: column;
  gap: 10px;
  background: var(--paper-2);
  border: 2px solid var(--line);
  border-radius: 8px;
  padding: 13px 14px;
  text-decoration: none;
  color: inherit;
  transition: border-color 0.12s ease, transform 0.12s ease;
}}
a.cal-card:hover {{ border-color: var(--blue); transform: translateY(-1px); }}
a.cal-card:focus-visible {{ outline: 2px solid var(--blue); outline-offset: 2px; }}

.cal-card-img {{ width: 100%; height: 120px; object-fit: contain; background: var(--img-bg); border: 1px solid var(--line); border-radius: 6px; }}
.cal-card-img-empty {{ background: var(--img-bg); }}

.cal-card-top {{ display: flex; justify-content: space-between; align-items: center; }}
.cal-card-date {{
  font-family: 'Plex Mono', monospace;
  font-size: 11px;
  font-weight: 600;
  color: var(--blue);
}}
.cal-card-name {{ font-size: 14px; font-weight: 600; line-height: 1.32; }}
.insiders-badge {{
  display: flex;
  align-items: flex-start;
  gap: 6px;
  font-size: 11px;
  font-weight: 600;
  line-height: 1.4;
  padding: 7px 10px;
  border-radius: 6px;
  background: var(--gold-soft);
  border: 1px solid var(--gold-fill);
  color: var(--gold);
}}
.insiders-badge .star {{ flex-shrink: 0; font-size: 12px; }}
.cal-card-bottom {{ display: flex; justify-content: space-between; align-items: center; margin-top: auto; }}
.cal-card-price {{ font-family: 'Plex Mono', monospace; font-size: 13px; font-weight: 600; }}

.badge-circle {{
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  border-radius: 50%;
  border: 2px solid var(--ink);
  line-height: 1;
}}
.badge-circle .n {{ font-family: 'Plex Mono', monospace; font-size: 11px; font-weight: 700; }}
.badge-circle .u {{ font-size: 7px; font-weight: 700; letter-spacing: 0.04em; color: var(--ink-muted); margin-top: 1px; }}

/* ---- designer program ---- */
.bdp-series {{ display: grid; grid-template-columns: 130px 1fr; gap: 16px; margin-bottom: 28px; }}
.bdp-series-label {{ padding-top: 2px; min-width: 0; }}
.bdp-series-name {{ font-family: 'Rubik Var', sans-serif; font-weight: 700; font-size: 13.5px; }}
.bdp-series-count {{ margin-top: 6px; font-size: 10px; font-weight: 700; letter-spacing: 0.04em; color: var(--ink-muted); }}
.theme-tag.bdp-phase {{ display: inline-block; margin-top: 6px; background: var(--gold-soft); border-color: var(--gold-fill); color: var(--gold); }}
.date-pill.bdp-milestone {{ display: block; width: 100%; max-width: 100%; box-sizing: border-box; white-space: normal; line-height: 1.35; margin-top: 8px; border-radius: 8px; }}

.bdp-cards {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(180px, 1fr)); gap: 12px; }}
.bdp-empty {{ font-size: 13px; color: var(--ink-muted); padding: 13px 0; }}

a.bdp-card {{
  display: flex;
  flex-direction: column;
  gap: 10px;
  background: var(--paper-2);
  border: 2px solid var(--line);
  border-radius: 8px;
  padding: 13px 14px;
  text-decoration: none;
  color: inherit;
  transition: border-color 0.12s ease, transform 0.12s ease;
}}
a.bdp-card:hover {{ border-color: var(--gold); transform: translateY(-1px); }}
a.bdp-card:focus-visible {{ outline: 2px solid var(--gold); outline-offset: 2px; }}

.bdp-card-img {{ width: 100%; height: 120px; object-fit: contain; background: var(--img-bg); border: 1px solid var(--line); border-radius: 6px; }}
.bdp-card-img-empty {{ background: var(--img-bg); }}
.bdp-card-name {{ font-size: 14px; font-weight: 600; line-height: 1.32; }}
.bdp-card-bottom {{ display: flex; justify-content: space-between; align-items: center; margin-top: auto; }}
.bdp-card-minifigs {{ font-family: 'Plex Mono', monospace; font-size: 11.5px; color: var(--ink-muted); }}

/* ---- retiring table ---- */
.table-wrap {{ max-height: 68vh; overflow: auto; border: 2px solid var(--line); border-radius: 8px; background: var(--paper-2); }}
table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
thead th {{
  position: sticky;
  top: 0;
  background: var(--paper-2);
  text-align: left;
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  color: var(--ink-muted);
  padding: 10px 14px;
  border-bottom: 2px solid var(--ink);
  white-space: nowrap;
}}
tbody td {{ padding: 8px 14px; border-bottom: 1px solid var(--line); vertical-align: middle; }}
tbody tr:last-child td {{ border-bottom: none; }}
tbody tr:hover {{ background: var(--paper); }}

thead th[onclick] {{ cursor: pointer; user-select: none; }}
thead th[onclick]:hover {{ color: var(--ink); }}
thead th[data-dir]::after {{ font-size: 9px; margin-left: 4px; }}
thead th[data-dir="asc"]::after {{ content: "\\25B2"; }}
thead th[data-dir="desc"]::after {{ content: "\\25BC"; }}

td.thumb-cell {{ padding: 6px 0 6px 14px; width: 44px; }}
.row-thumb {{ width: 36px; height: 36px; object-fit: contain; background: var(--img-bg); border: 1px solid var(--line); border-radius: 5px; display: block; }}
.row-thumb-empty {{ background: var(--img-bg); }}

.date-pill {{
  display: inline-flex;
  font-size: 11.5px;
  font-weight: 600;
  padding: 3px 9px;
  border-radius: 100px;
  border: 1px solid var(--line);
  white-space: nowrap;
}}
.date-pill.urgent {{ background: var(--red-soft); border-color: var(--red); color: var(--red); }}
.date-pill.soon {{ background: var(--gold-soft); border-color: var(--gold-fill); color: var(--gold); }}
.date-pill.neutral {{ color: var(--ink-muted); }}
td.confirm {{ white-space: nowrap; color: var(--ink-muted); font-size: 12px; }}
tr.year-divider td {{
  background: var(--paper);
  padding: 9px 14px;
  border-bottom: 2px solid var(--line);
}}
.year-divider-row {{ display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }}
.year-divider-label {{
  font-family: 'Rubik Var', sans-serif;
  font-weight: 700;
  font-size: 12.5px;
  letter-spacing: 0.02em;
  color: var(--ink-muted);
}}
.year-divider-download {{
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 10px;
  border-radius: 5px;
  background: var(--red);
  text-decoration: none;
  font-family: 'Plex Mono', monospace;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.02em;
  color: var(--paper);
}}
.year-divider-download:hover {{ opacity: 0.85; }}
.year-divider-download:focus-visible {{ outline: 2px solid var(--red); outline-offset: 2px; }}
.year-divider-download .n {{ opacity: 0.75; }}

a.row-link {{ text-decoration: none; font-weight: 500; }}
a.row-link:hover {{ text-decoration: underline; color: var(--red); }}

a.row-download {{
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  border-radius: 5px;
  border: 1px solid var(--line);
  background: var(--paper-2);
  color: var(--ink-muted);
  text-decoration: none;
  font-size: 12px;
}}
a.row-download:hover {{ border-color: var(--red); color: var(--red); }}
a.row-download:focus-visible {{ outline: 2px solid var(--red); outline-offset: 1px; }}

/* ---- gift with purchase ---- */
.gwp-cards {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 16px; }}

a.gwp-card {{
  display: flex;
  gap: 14px;
  background: var(--paper-2);
  border: 2px solid var(--line);
  border-radius: 8px;
  padding: 14px;
  text-decoration: none;
  color: inherit;
  transition: border-color 0.12s ease, transform 0.12s ease;
}}
a.gwp-card:hover {{ border-color: var(--green); transform: translateY(-1px); }}
a.gwp-card:focus-visible {{ outline: 2px solid var(--green); outline-offset: 2px; }}

.gwp-img {{ width: 72px; height: 72px; object-fit: contain; background: var(--img-bg); border: 1px solid var(--line); border-radius: 6px; flex-shrink: 0; }}
.gwp-img-empty {{ background: var(--img-bg); }}

.gwp-card-body {{ display: flex; flex-direction: column; gap: 6px; min-width: 0; }}
.gwp-card-top {{ display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }}
.theme-tag.insiders {{ background: var(--green-soft); border-color: var(--green); color: var(--green); }}
.theme-tag.announced {{ background: var(--blue-soft); border-color: var(--blue); color: var(--blue); }}
.theme-tag.exclusive {{
  background: var(--gold-soft);
  border-color: var(--gold-fill);
  color: var(--gold);
  font-size: 9.5px;
  max-width: 160px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  vertical-align: middle;
}}
.gwp-card-name {{ font-size: 14px; font-weight: 600; line-height: 1.3; }}
.gwp-card-qualify {{ font-size: 12px; color: var(--ink-muted); }}

a.gwp-card-future {{ flex-direction: column; gap: 0; padding: 0; overflow: hidden; }}
a.gwp-card-future:hover {{ border-color: var(--blue); }}
a.gwp-card-future:focus-visible {{ outline-color: var(--blue); }}
.gwp-future-img {{ width: 100%; height: 110px; object-fit: cover; object-position: left center; display: block; }}
.gwp-card-future .gwp-card-body {{ padding: 14px; }}

.gwp-future-heading {{ margin: 32px 0 16px; padding-top: 20px; border-top: 1px solid var(--line); }}
.gwp-future-heading h3 {{ font-family: 'Rubik Var', sans-serif; font-size: 15px; font-weight: 700; }}
.gwp-future-heading p {{ margin-top: 4px; font-size: 12.5px; color: var(--ink-muted); }}

footer.page-footer {{
  max-width: 1080px;
  margin: 40px auto 0;
  padding: 16px 20px 0;
  border-top: 1px solid var(--line);
  font-size: 11.5px;
  color: var(--ink-faint);
  display: flex;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
}}

@media (max-width: 760px) {{
  .shell {{ grid-template-columns: 1fr; gap: 18px; }}
  nav.chapters {{ position: static; flex-direction: row; overflow-x: auto; border-bottom: 2px solid var(--ink); padding-bottom: 8px; }}
  .chapter-btn {{ border-left: none; border-bottom: 3px solid var(--line); padding: 4px 12px 8px 0; flex-shrink: 0; }}
  .chapter-btn[data-accent="blue"].active {{ border-bottom-color: var(--blue); }}
  .chapter-btn[data-accent="red"].active {{ border-bottom-color: var(--red); }}
  .chapter-btn[data-accent="green"].active {{ border-bottom-color: var(--green); }}
  .chapter-btn[data-accent="gold"].active {{ border-bottom-color: var(--gold); }}
  .statusbar {{ flex-wrap: wrap; }}
}}
</style>
</head>
<body>

<div class="statusbar">
  <div class="wordmark">LEGO<span>&bull;</span>INTEL</div>
  <div class="status-right">
    <span>Updated <span class="mono">{updated_label}</span></span>
    <span>Next run <span class="mono">{next_run_label}</span></span>
    <button class="run-now" id="run-now-btn" onclick="runScraperNow()">Run now</button>
    <button class="refresh" onclick="location.reload()">Refresh</button>
  </div>
</div>

<div class="token-modal" id="token-modal">
  <div class="token-modal-box">
    <h3>Connect GitHub to run the scraper</h3>
    <p>This triggers the same scrape workflow shown in the repo&rsquo;s Actions tab, straight from your browser. It needs a GitHub token &mdash; stored only in this browser&rsquo;s local storage, never sent anywhere but GitHub&rsquo;s own API. Only someone with write access to the repo can actually make it run, so this is safe to leave on a public page.</p>
    <ol>
      <li>Open <a href="https://github.com/settings/personal-access-tokens/new" target="_blank" rel="noopener">github.com/settings/personal-access-tokens/new</a></li>
      <li>Under &ldquo;Repository access&rdquo;, choose <b>Only select repositories</b> &rarr; <code>lego-intelligence-agent</code></li>
      <li>Under &ldquo;Permissions&rdquo; &rarr; &ldquo;Repository permissions&rdquo;, set <b>Actions</b> to <b>Read and write</b></li>
      <li>Generate the token, then paste it below</li>
    </ol>
    <input type="password" id="token-input" placeholder="github_pat_&hellip;" autocomplete="off">
    <div class="token-modal-actions">
      <button onclick="saveToken()">Save &amp; run</button>
      <button onclick="closeTokenModal()">Cancel</button>
    </div>
    <p class="token-status" id="token-status"></p>
  </div>
</div>

<div class="shell">
  <nav class="chapters">
    <button class="chapter-btn active" data-accent="blue" data-target="panel-calendar" onclick="showPanel(this)">
      <span class="num">01</span><span class="name">Calendar</span>
    </button>
    <button class="chapter-btn" data-accent="red" data-target="panel-retiring" onclick="showPanel(this)">
      <span class="num">02</span><span class="name">Retiring soon</span>
    </button>
    <button class="chapter-btn" data-accent="green" data-target="panel-gwp" onclick="showPanel(this)">
      <span class="num">03</span><span class="name">Gift w/ purchase</span>
    </button>
    <button class="chapter-btn" data-accent="gold" data-target="panel-bdp" onclick="showPanel(this)">
      <span class="num">04</span><span class="name">Designer Program</span>
    </button>
  </nav>

  <main>
    <section class="panel active" data-accent="blue" id="panel-calendar">
      <div class="panel-head">
        <div class="title-block">
          <div class="panel-num display">01</div>
          <div class="panel-title">
            <h2>Release calendar</h2>
            <p>Upcoming sets from LEGO.com&rsquo;s own &ldquo;Coming soon&rdquo; listing, by month.</p>
          </div>
        </div>
        <div class="panel-stat">{calendar_stat}</div>
      </div>
      <div class="panel-search">
        <input type="text" placeholder="Search by name or theme&hellip;" oninput="filterCards(this,'panel-calendar','.cal-card','.cal-month')">
      </div>
      {calendar_body}
      <p class="no-matches" id="no-matches-calendar">No sets match your search.</p>
    </section>

    <section class="panel" data-accent="red" id="panel-retiring">
      <div class="panel-head">
        <div class="title-block">
          <div class="panel-num display">02</div>
          <div class="panel-title">
            <h2>Retiring soon</h2>
            <p>Tracked by Brick Tap&rsquo;s sheet, organized by retirement year, cross-checked against Brick Fanatics.</p>
          </div>
        </div>
        <div class="panel-stat">{retiring_stat}</div>
      </div>
      <div class="panel-search">
        <div class="panel-search-row">
          <input type="text" id="retiring-search" placeholder="Search by name, set #, or theme&hellip;" oninput="filterRetiring()">
          <div class="price-filter">
            <span>Price</span>
            <input type="number" id="retiring-price-min" placeholder="Min" min="0" step="1" oninput="filterRetiring()">
            <span>&ndash;</span>
            <input type="number" id="retiring-price-max" placeholder="Max" min="0" step="1" oninput="filterRetiring()">
          </div>
          <div class="price-filter">
            <span>Retiring</span>
            <select id="retiring-yearmonth" onchange="filterRetiring()">{retiring_yearmonth_options}</select>
          </div>
          <div class="price-filter">
            <span>Theme</span>
            <select id="retiring-theme-download" onchange="updateThemeDownload()">{retiring_theme_download_options}</select>
            <a id="retiring-theme-download-btn" class="year-divider-download" href="#" download style="display:none">&#8681; Download</a>
          </div>
        </div>
      </div>
      {retiring_body}
      <p class="no-matches" id="no-matches-retiring">No sets match your search.</p>
    </section>

    <section class="panel" data-accent="green" id="panel-gwp">
      <div class="panel-head">
        <div class="title-block">
          <div class="panel-num display">03</div>
          <div class="panel-title">
            <h2>Gift with purchase</h2>
            <p>Currently active GWP promotions, straight from LEGO.com, plus any future ones LEGO has pre-announced for an upcoming set (rare, but it happens for flagship releases).</p>
          </div>
        </div>
        <div class="panel-stat">{gwp_stat}</div>
      </div>
      <div class="panel-search">
        <input type="text" placeholder="Search by name&hellip;" oninput="filterCards(this,'panel-gwp','.gwp-card',null)">
      </div>
      {gwp_body}
      {future_gwp_body}
      <p class="no-matches" id="no-matches-gwp">No promotions match your search.</p>
    </section>

    <section class="panel" data-accent="gold" id="panel-bdp">
      <div class="panel-head">
        <div class="title-block">
          <div class="panel-num display">04</div>
          <div class="panel-title">
            <h2>Designer Program</h2>
            <p>Fan-designed sets that reached Finalist status on BrickLink and are working toward production, grouped by series.</p>
          </div>
        </div>
        <div class="panel-stat">{bdp_stat}</div>
      </div>
      <div class="panel-search">
        <input type="text" placeholder="Search by name or series&hellip;" oninput="filterCards(this,'panel-bdp','.bdp-card','.bdp-series')">
      </div>
      {bdp_body}
      <p class="no-matches" id="no-matches-bdp">No designs match your search.</p>
    </section>
  </main>
</div>

<footer class="page-footer">
  <span>Sources: lego.com &middot; brickset.com &middot; bricktap.org &middot; brickfanatics.com &middot; bricklink.com</span>
  <span>Auto-refreshes every {refresh_minutes} min &middot; data regenerates 6am &amp; 6pm daily</span>
</footer>

<script>
function showPanel(btn) {{
  document.querySelectorAll('.chapter-btn').forEach(b => b.classList.remove('active'));
  document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
  btn.classList.add('active');
  document.getElementById(btn.dataset.target).classList.add('active');
}}

function sortTable(colIndex, header) {{
  const table = header.closest('table');
  const tbody = table.querySelector('tbody');
  const dir = header.dataset.dir === 'asc' ? 'desc' : 'asc';

  table.querySelectorAll('th').forEach(th => {{ delete th.dataset.dir; th.classList.remove('sorted'); }});
  header.dataset.dir = dir;
  header.classList.add('sorted');

  // Year-divider rows (see render_retiring) only make sense in the
  // table's default date order — any other sort scrambles their meaning,
  // so drop them rather than leave them stranded in the wrong spot (or
  // crash: a divider has one colspan <td>, not one per real column, so
  // indexing into it like a data row below would throw).
  tbody.querySelectorAll('tr.year-divider').forEach(tr => tr.remove());

  const rows = Array.from(tbody.querySelectorAll('tr'));
  rows.sort((a, b) => {{
    const av = a.children[colIndex].dataset.sort || '';
    const bv = b.children[colIndex].dataset.sort || '';
    const numeric = av !== '' && bv !== '' && !isNaN(av) && !isNaN(bv);
    const cmp = numeric ? (Number(av) - Number(bv)) : av.localeCompare(bv);
    return dir === 'asc' ? cmp : -cmp;
  }});

  rows.forEach(r => tbody.appendChild(r));
}}

function filterCards(input, panelId, itemSelector, groupSelector) {{
  const panel = document.getElementById(panelId);
  const query = input.value.trim().toLowerCase();
  let visibleCount = 0;

  panel.querySelectorAll(itemSelector).forEach(item => {{
    const match = item.textContent.toLowerCase().includes(query);
    item.style.display = match ? '' : 'none';
    if (match) visibleCount++;
  }});

  if (groupSelector) {{
    panel.querySelectorAll(groupSelector).forEach(group => {{
      const items = Array.from(group.querySelectorAll(itemSelector));
      // A group with no items to filter (e.g. a BDP series with no
      // finalists announced yet) has nothing to hide — leave it visible
      // rather than reading false from .some() on an empty array.
      const anyVisible = items.length === 0 || items.some(item => item.style.display !== 'none');
      group.style.display = anyVisible ? '' : 'none';
    }});
  }}

  const noMatches = document.getElementById(panelId.replace('panel-', 'no-matches-'));
  if (noMatches) noMatches.style.display = visibleCount === 0 ? '' : 'none';
}}

// Retiring soon has its own filter (rather than reusing filterCards) since
// it combines the usual text search with a price range and a retirement
// year+month picker — a row must pass all three. Price comes off the
// price <td>'s own data-sort value (col index 5) rather than re-parsing
// display text; 999999 means "no price data" (see render_retiring), which
// an active price filter should exclude rather than treat as a real
// value. The retirement picker is a dropdown of the actual year-month
// combinations present in the data (col index 6's data-yearmonth, e.g.
// "2027-07") rather than a free-form range, since real retirement dates
// cluster into a handful of waves rather than spreading evenly.
function filterRetiring() {{
  const panel = document.getElementById('panel-retiring');
  const query = document.getElementById('retiring-search').value.trim().toLowerCase();

  const minPriceRaw = document.getElementById('retiring-price-min').value;
  const maxPriceRaw = document.getElementById('retiring-price-max').value;
  const minPrice = minPriceRaw === '' ? null : parseFloat(minPriceRaw);
  const maxPrice = maxPriceRaw === '' ? null : parseFloat(maxPriceRaw);
  const priceActive = minPrice !== null || maxPrice !== null;

  const yearmonth = document.getElementById('retiring-yearmonth').value;

  let visibleCount = 0;
  const rows = Array.from(panel.querySelectorAll('tbody tr'));

  rows.forEach(row => {{
    if (row.classList.contains('year-divider')) return; // visibility set below, once its group is known

    const textMatch = row.textContent.toLowerCase().includes(query);

    let priceMatch = true;
    if (priceActive) {{
      const price = parseFloat(row.cells[5].dataset.sort);
      const hasPrice = !isNaN(price) && price < 999999;
      priceMatch = hasPrice && (minPrice === null || price >= minPrice) && (maxPrice === null || price <= maxPrice);
    }}

    const yearMatch = !yearmonth || row.cells[6].dataset.yearmonth === yearmonth;

    const match = textMatch && priceMatch && yearMatch;
    row.style.display = match ? '' : 'none';
    if (match) visibleCount++;
  }});

  // A year-divider (absent entirely once a non-default sort has removed
  // it — see sortTable()) stays visible only if at least one row in its
  // group, up to the next divider, is still visible.
  let currentDivider = null;
  let groupHasVisible = false;
  rows.forEach(row => {{
    if (row.classList.contains('year-divider')) {{
      if (currentDivider) currentDivider.style.display = groupHasVisible ? '' : 'none';
      currentDivider = row;
      groupHasVisible = false;
    }} else if (row.style.display !== 'none') {{
      groupHasVisible = true;
    }}
  }});
  if (currentDivider) currentDivider.style.display = groupHasVisible ? '' : 'none';

  const noMatches = document.getElementById('no-matches-retiring');
  if (noMatches) noMatches.style.display = visibleCount === 0 ? '' : 'none';
}}

// The theme picker's <option value> is the zip's own path (see
// render_retiring) — no separate theme-to-URL lookup needed here, just
// point the download button at whichever option is selected and reveal
// it, or hide it again for the empty "Choose a theme..." option.
function updateThemeDownload() {{
  const select = document.getElementById('retiring-theme-download');
  const btn = document.getElementById('retiring-theme-download-btn');
  if (select.value) {{
    btn.href = select.value;
    btn.style.display = '';
  }} else {{
    btn.style.display = 'none';
  }}
}}

const GH_TOKEN_KEY = 'lego_gh_token';
const GH_DISPATCH_URL = 'https://api.github.com/repos/Brandino101234/lego-intelligence-agent/actions/workflows/scrape.yml/dispatches';

// Some browsers/modes (Safari private browsing, restrictive privacy
// settings) throw on any localStorage access rather than just returning
// null — wrapped so that degrades to "no saved token" instead of a dead
// button.
function readSavedToken() {{
  try {{ return localStorage.getItem(GH_TOKEN_KEY); }} catch (e) {{ return null; }}
}}
function saveTokenToStorage(token) {{
  try {{ localStorage.setItem(GH_TOKEN_KEY, token); }} catch (e) {{ /* not persisted this session, still usable below */ }}
}}
function clearSavedToken() {{
  try {{ localStorage.removeItem(GH_TOKEN_KEY); }} catch (e) {{}}
}}

function runScraperNow() {{
  const token = readSavedToken();
  if (!token) {{
    openTokenModal();
    return;
  }}
  dispatchWorkflow(token);
}}

function openTokenModal() {{
  document.getElementById('token-modal').classList.add('open');
}}

function closeTokenModal() {{
  document.getElementById('token-modal').classList.remove('open');
  document.getElementById('token-status').textContent = '';
}}

function saveToken() {{
  const token = document.getElementById('token-input').value.trim();
  if (!token) return;
  saveTokenToStorage(token);
  dispatchWorkflow(token);
}}

async function dispatchWorkflow(token) {{
  const btn = document.getElementById('run-now-btn');
  const status = document.getElementById('token-status');
  const originalLabel = btn.textContent;
  btn.disabled = true;
  btn.textContent = 'Starting…';

  try {{
    const resp = await fetch(GH_DISPATCH_URL, {{
      method: 'POST',
      headers: {{
        'Authorization': 'Bearer ' + token,
        'Accept': 'application/vnd.github+json',
        'Content-Type': 'application/json',
      }},
      body: JSON.stringify({{ ref: 'main' }}),
    }});

    if (resp.status === 204) {{
      btn.textContent = 'Started ✓';
      closeTokenModal();
      setTimeout(() => {{ btn.textContent = originalLabel; btn.disabled = false; }}, 6000);
      return;
    }}

    if (resp.status === 401 || resp.status === 403 || resp.status === 404) {{
      clearSavedToken();
      status.textContent = 'That token was rejected (HTTP ' + resp.status + ') — it may be invalid, expired, or missing Actions write access on this repo. Try again.';
    }} else {{
      const body = await resp.text();
      status.textContent = 'GitHub returned an error (HTTP ' + resp.status + '): ' + body.slice(0, 200);
    }}
  }} catch (e) {{
    status.textContent = 'Request failed: ' + e.message;
  }}

  btn.textContent = originalLabel;
  btn.disabled = false;
  openTokenModal();
}}

setTimeout(() => location.reload(), {refresh_minutes} * 60 * 1000);
</script>
</body>
</html>
"""


def build() -> Path:
    retiring = load_json(RETIRING_PATH, {})
    calendar = load_json(CALENDAR_PATH, {"months": {}})
    gwp = load_json(GWP_PATH, {})
    bdp = load_json(BDP_PATH, {})
    bdp_series = load_json(BDP_SERIES_PATH, {})

    now = datetime.now()
    today = now.date()

    calendar_stat, calendar_body = render_calendar(calendar, today)
    retiring_stat, retiring_body, retiring_yearmonth_options, retiring_theme_download_options = render_retiring(retiring, today)
    gwp_stat, gwp_body = render_gwp(gwp, today)
    future_gwp_count, future_gwp_cards = render_future_gwp(calendar)
    bdp_stat, bdp_body = render_bdp(bdp, bdp_series, today)

    future_gwp_body = ""
    if future_gwp_cards:
        future_gwp_body = f'''
      <div class="gwp-future-heading">
        <h3>Announced for an upcoming set</h3>
        <p>Not live yet &mdash; LEGO has pre-revealed these ahead of the set&rsquo;s own launch.</p>
      </div>
      {future_gwp_cards}'''
        gwp_stat += f" &middot; {future_gwp_count} announced"

    page = PAGE_TEMPLATE.format(
        fonts_css=FONTS_CSS,
        updated_label=now.strftime("%b %-d, %-I:%M %p"),
        next_run_label=next_run_after(now).strftime("%-I:%M %p"),
        calendar_stat=calendar_stat,
        calendar_body=calendar_body,
        retiring_stat=retiring_stat,
        retiring_body=retiring_body,
        retiring_yearmonth_options=retiring_yearmonth_options,
        retiring_theme_download_options=retiring_theme_download_options,
        gwp_stat=gwp_stat,
        future_gwp_body=future_gwp_body,
        gwp_body=gwp_body,
        bdp_stat=bdp_stat,
        bdp_body=bdp_body,
        refresh_minutes=REFRESH_MINUTES,
    )

    out_path = SITE_DIR / "index.html"
    out_path.write_text(page, encoding="utf-8")
    print(f"Wrote {out_path} ({len(page):,} bytes)")
    return out_path


if __name__ == "__main__":
    build()
