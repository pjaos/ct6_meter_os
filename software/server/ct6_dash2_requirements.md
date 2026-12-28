# ct6_dash2 – Requirements (v1)

Status: agreed 2026-11-20. **Implemented 2026-11-20/22** on branch `ct6_dash2`:
- patch `0001-Add-ct6_dash2-…patch`: the parity build;
- patch `0002-ct6_dash2-collapsed-kWh-bar-above-the-plot.patch`: the layout change in section 4;
- patch `0003-ct6_dash2-Live-tab.patch`: the Live tab (section 11);
- patch `0004-ct6_dash2-Energy-plot-daily-monthly-kWh-bars.patch`: the Energy plot (section 12);
- patch `0005-ct6_dash2-CSV-export.patch`: CSV export (section 13);
- patch `0006-ct6_dash2-SQLite-backend-ct6_app-databases.patch`: the SQLite backend (section 14);
- patch `0007-ct6_dash2-optional-login.patch`: optional login (section 15);
- patch `0008-ct6_dash2-fix-startup-failure-when-installed-version.patch`: a fix for startup from the installed wheel (version lookup);
- patches `0009`/`0010`: the browser tab and header title "CT6 Dashboard 2";
- patch `0011-ct6_dash2-cost-estimates-with-Intelligent-Octopus-Go.patch`: cost estimates with the EV charging off-peak rule (section 10);
- patch `0012-ct6_dash2-shorter-device-tab-bar-icon-beside-label-f.patch`: a 36 px device tab bar (was 72 px), giving the chart more height (section 4);
- patch `0013-ct6_dash2-tariff-neutral-wording-for-the-EV-charging.patch`: the GUI describes the EV rule without naming a tariff, since other smart EV tariffs work the same way (section 10);
- patch `0014-ct6_dash2-faster-costs-over-long-ranges.patch`: faster cost calculation and a cache of completed days (section 10);
- patch `0015-ct6_dash2-Heat-pump-tab-heating-cooling-run-days.patch`: the Heat pump tab (section 16);
- patch `0016-ct6_dash2-solar-and-battery-self-consumption-figures.patch`: solar and battery self-consumption figures (section 17);
- patch `0017-ct6_dash2-solar-sign-detection-plot-relative-battery.patch`: solar CT sign detection, plot-relative sign wording, the battery sign check and "% from solar" (section 17);
- patch `0018-ct6_dash2-show-the-share-of-minutes-with-data-for-th.patch`: minutes-with-data coverage for the grid, solar and battery CTs (section 17);
- patch `0019-ct6_dash2-light-theme-option.patch`: light theme option (section 18);
- patch `0020-ct6_dash2-show-data-gaps-as-breaks-in-plot-lines.patch`: data gaps shown as breaks in plot lines (section 19);
- patch `0021-ct6_dash2-remembered-display-settings.patch`: remembered display settings (section 20);
- patch `0022-ct6_dash2-period-overlay.patch`: period overlay (section 21);
- patch `0023-ct6_dash2-re-read-finer-data-when-zoomed-in.patch`: finer data when zoomed in (section 22);
- patch `0024-ct6_dash2-fix-message-too-large-when-zooming-in-on-a.patch`: fix for "message too large" when zooming in on a big plot, and keep the data when there's nothing finer (section 22);
- patch `0025` (2026-12-19): README section with screenshots;
- patch `0026-ct6_dash2-raw-JSON-on-the-Live-tab.patch` (2026-12-28): raw JSON on the Live tab, and `ct6_db_store --json` / `ct6_app --json` (section 23);
- patch `0027-ct6_dash2-peak-day-time-of-day-and-import-export.patch` (2026-12-28): peak day finder by time of day and import/export (section 24);
- patch `0028-ct6_db_store-pretty-print-json-on-a-terminal.patch` (2026-12-28): `--json` output is indented on a terminal (section 23);
- patch `0029-ct6_dash2-find-peak-kW.patch` (2026-12-28): peak kW as well as peak daily kWh (section 24).

An earlier, different set of patches 0003–0006 (cost estimates with a fixed off-peak window only) was built and then removed on 2026-11-20 because it costed IOG daytime slots at peak. Patch 0011 brings costs back with the EV slot rule; see section 10.

Section 9 lists where the build differs from the original plan. Section 8 gives the agreed order for the remaining features.

## 1. Purpose
A NiceGUI-based replacement dashboard for CT6 energy monitor data, providing feature parity with the existing Bokeh `ct6_dash.py`. It runs alongside `ct6_dash.py`, which is left unchanged.

## 2. Scope
- **v1 = parity** with `ct6_dash.py` (see section 5), plus the agreed extras in section 8.
- Optional login, with several users at once (section 15).
- Reads MySQL (as written by `ct6_db_store.py`) or SQLite (as written by `ct6_app`), chosen in the config or with `--sqlite` (section 14). The GUI doesn't depend on the backend.

## 3. Architecture

### 3.1 Modules
| Module | Responsibility |
|---|---|
| `ct6/ct6_dash2.py` | Entry point: argparse, config (`CT6Dash2Config`, including the backend and login settings), BootManager (systemd), starts NiceGUI. Console script `ct6_dash2 = "ct6.ct6_dash2:main"`. Gets the version with `get_program_version("ct6")`. |
| `ct6/ct6_dash2_gui.py` | NiceGUI page, layout, widgets, per-client state (`_ClientSession`), the queue-polling timer, the Live tab, the Energy view, CSV download, costs, self-consumption and the Tariff & CT roles dialog, the Heat pump tab, the login middleware, login page and Log out. No SQL. |
| `ct6/ct6_dash2_prefs.py` | Remembered display settings: `Prefs` (per browser via `app.storage.user`, or per user via `UserPrefsFile`). No NiceGUI dependency. |
| `ct6/ct6_dash2_auth.py` | Login logic with no NiceGUI dependency: checks users against the `ct6_dash_mgr` credentials file, failed-login lockout, session validity, the cookie-signing secret file and safe redirects. |
| `ct6/ct6_tariff.py` | Tariff model (window, rate periods, EV charging off-peak rule), site CT roles (`CTRef`, `SiteRoles`: grid, EV, solar, battery), JSON settings store (which also holds the Heat pump tab settings), cost calculation. Pure Python. |
| `ct6/ct6_selfuse.py` | Solar and battery self-consumption figures from half-hour energy (section 17). Pure Python. |
| `ct6/ct6_heatpump.py` | Heat pump tab logic: `HeatPumpSettings`, day classification (reusing `classifyDays` from `ct6_heatpump_days.py`), monthly totals, chart data, CSV. Pure Python. |
| `ct6/ct6_data.py` | Backend-independent data logic: date-range presets, resolution→table mapping, kWh calculation, peak-day calculation, series building, downsampling, live helpers, energy bars, CSV conversion. Pure Python. |
| `lib/json_stream.py` | `JSONStreamServer` (run by the collectors), `JSONStreamClient`, `print_json_stream()` (`--json`) and `LatestJSONReader` (used by the Live tab's JSON window). Section 23. |
| `ct6/ct6_data_source.py` | `CT6DataSource` abstract interface, `MySQLDataSource`, `SQLiteDataSource`, `HalfHourEnergyCache`, and `create_data_source_factory()` which picks the backend. |

### 3.2 Data source interface
- `list_devices() -> list[DeviceInfo]`: one per CT6 database (MySQL) or DB file (SQLite), with:
  - the META data (HW assembly and CT port names);
  - `first_date`, the date of the earliest data.
- `count_rows(device_id, start, stop, resolution) -> int`
- `read_rows(device_id, start, stop, resolution) -> list[dict]`: reads from `CT6_SENSOR` / `CT6_SENSOR_MINUTE` / `CT6_SENSOR_HOUR` / `CT6_SENSOR_DAY`.
- `daily_averages(device_id, column, start, stop) -> list[dict(day, avg_w, sample_count)]`: used by the peak-day finder.
- `half_hour_energy(device_id, column, start, stop) -> list[dict(slot, pos_kwh, neg_kwh, minutes)]`: totals the minute table per half-hour in SQL, with the number of minute rows. Used for costs, self-consumption and data coverage.
- `period_energy(device_id, columns, start, stop, bucket) -> list[dict(period, <col>_pos, <col>_neg)]`: totals the minute table per day or month in SQL. Used by the Energy view and its CSV export.
- `daily_run_time(device_id, column, threshold_w, start, stop) -> list[dict(day, on_minutes, minutes, peak_w, kwh)]`: per-day heat pump figures from the minute table, using the absolute power. Used by the Heat pump tab.
- `recent_rows(device_id, since) -> list[dict]`: full-resolution rows newer than `since`. Used by the Live tab.
- `latest_timestamp(device_id) -> datetime | None`: newest full-resolution row. Used by the Live tab.
- `close()`. Instances are context managers.
- `create_data_source_factory(config, sqlite_path=None)` returns a callable that makes a new instance of the selected backend. Each worker thread makes its own (no connection is shared between threads).
- For the minute-table aggregates, each minute row counts as one minute at that power.
- Queries are parameterised. Database and column names are checked against a strict pattern.
- Device IDs: the database name (MySQL) or the absolute `.db` file path (SQLite).

### 3.3 Threading model
- Every user action that touches the database runs in a worker thread.
- Workers send results to the GUI as dicts on a `queue.Queue`.
- **One queue per browser client**, created inside the `@ui.page` function together with that client's `ui.timer(0.1, …)`.
- The timer drains up to 200 waiting messages on each tick and updates widgets.
- Every request carries an incrementing **job ID**. Messages from stale jobs are dropped, so a newer request always wins.
- **Live tab requests use their own counter (`live_id`)** and the `live` message type. They never cancel a plot read or disable the controls, and plot reads never cancel them.
- Message types: `status`, `devices`, `plot_data`, `summary_row`, `cost`, `selfuse`, `peak_result`, `download`, `live`, `zoom`, `heatpump`, `enable_controls`, `error`, `done`. Each message dict holds `type`, `job_id` (or `live_id`) and its payload.
- Device discovery also runs as a job when a page loads. The tabs are built when its `devices` message arrives.
- While a job runs, the action controls are disabled. They are re-enabled on `done`.
- Password checks (argon2) run with `run.io_bound`, outside the GUI event loop.

### 3.4 Plotting
- Uses `ui.echart` (Apache ECharts).
- Time x-axis, a legend that can be clicked to hide series, axis tooltip, `dataZoom` (slider plus mouse-wheel zoom), and a toolbox (box zoom, restore, save as image).
- `--maxpp` (default 86400) limits how many rows one plot may read. Above it, the user is asked to reduce the resolution, as in `ct6_dash`.
- `--maxdp` (default 20000) limits the points per trace sent to the browser. Longer traces are reduced with min/max bucketing so peaks are kept. ECharts `sampling: 'lttb'` is also enabled.
- kWh is always calculated from the full data, never from the reduced trace.
- At Hour and Day resolution an extra point is added at the end of each period so the plot is stepped, as in `ct6_dash`.
- The chart element is rebuilt when switching between the time-series (line) and Energy (bar) layouts, because ECharts doesn't reliably change axis type in place.
- A CT keeps the same colour in the line plots and the Energy bars.

## 4. GUI layout
- **Title:** "CT6 Dashboard 2" in the browser tab and the header.
- **Header:** the title, software version and a theme button (section 18). When login is enabled, it also shows the logged-in username and a **Log out** button.
- **Left drawer** holding all controls, including **Download CSV** and **Tariff & CT roles** under **Update**. It is open by default on wide screens and closed on phones, with a toggle button in the header.
- **Main area:** a **Live** tab first (section 11), then **one tab per CT6 device**, then the **Heat pump** tab (section 16). The first device tab is selected on startup.
  - The tab bar is compact (dense, 36 px high), with the Live and Heat pump icons beside their labels (patch 0012).
- **In each device tab, from top to bottom:**
  - **Plot-type selector:** Power (kW, or kVA by power type), Power Factor, AC Voltage, AC Frequency, Temperature, WiFi RSSI, Energy.
    - On Energy, an Auto/Day/Month selector appears beside it.
    - The status message sits on the same row and wraps underneath it on narrow screens.
  - **kWh bar:** a collapsible bar, **collapsed by default**.
    - Collapsed, its header shows two or three lines:
      - the kWh line, with this device's CT kWh totals;
      - the £ cost line, which covers the whole site's grid import (not just this tab's CTs) and is the same on every tab (section 10). An ⓘ tooltip explains how off-peak was decided. The wording was kept short on purpose; the user decided not to lengthen it;
      - the ☀ solar & battery line, shown only when a solar or battery CT is set (section 17). Whole site, with an ⓘ tooltip.
    - Opening it shows the kWh table, the cost breakdown table and the Solar & battery table side by side, on one row. The row scrolls (horizontally if narrow, vertically beyond 300 px) instead of wrapping, so the chart keeps its space.
    - The open/closed state is shared by all tabs and kept when data is reloaded.
    - The bar is shown on Power, Power Factor and Energy, and hidden on the other plots.
  - **The chart.** It takes the remaining height (`CHART_OFFSET_PX` = 221, +20 px for the solar & battery line), which is recalculated when the kWh bar opens or closes, so the page always fits the window without scrolling.
- Changing tab, or changing the plot type, re-reads the data for the selected device using the current settings.

## 5. Parity feature list
1. Date presets: Today, Yesterday, This week, Last week, This month, Last month, This year, Last year. Each preset also sets the resolution and switches to the Power plot (except on the Energy view, which stays on Energy).
2. Start and stop date pickers, each with < and > day-step buttons, plus HH:MM start and stop time inputs (with a time picker).
3. Update button: re-reads using the current settings. On the Live tab it refreshes immediately.
4. Resolution: Sec / Min / Hour / Day (default Min), mapped to the main and derived tables.
5. Power type: Active / Reactive / Apparent.
6. Polarity: "Import is positive" / "Import is negative". The default is set by the `--negative` option.
7. Plots for Power Factor, AC Voltage, AC Frequency, Temperature and WiFi RSSI, with the matching y-axis units (Power Factor, Volts, Hz, °C, dBm).
8. kWh summary table per CT: total, positive (green) and negative (orange). It is calculated as in `ct6_dash_gui._calcKWH`, including how the columns behave when inverted. Values never show "-0.00".
9. Peak daily kWh finder: choose a CT port and click "Find Peak Day". The result shows below the button. (Time of day and import/export options: section 24.)
10. Help tooltips on the resolution, power type, polarity, peak kWh and Energy bucket controls.
11. Status and error messages.
12. Opens a local browser on start unless `-n` is given.
13. Today's data is shown on startup (or the remembered date preset, section 20).
14. Optional server login using the `ct6_dash` users (`SERVER_LOGIN`, `ct6_dash_mgr`).

## 6. CLI and config
- CLI options as in `ct6_dash.py`:
  - `-d/--debug`
  - `-c/--configure`
  - `-f/--config_file`
  - `--negative`
  - `-n/--no_gui`
  - `-s/--enable_syslog`
  - `-m/--maxpp`
  - BootManager args
- New options:
  - `--maxdp`;
  - `--sqlite PATH`, which reads `ct6_app`'s SQLite files from PATH for that run, overriding the configured backend.
- systemd support via p3lib `BootManager`, as in `ct6_dash.py`.
- Separate config file (`ct6Dash2.cfg`, alongside `ct6Dash.cfg`) so it can coexist with `ct6_dash`. It holds:
  - **`DB_BACKEND`**: `mysql` (default) or `sqlite`;
  - **`SQLITE_DB_PATH`**: the folder holding `ct6_app`'s `.db` files (default `~/.config/ct6_app`);
  - MySQL host, port, username and password (used when `DB_BACKEND` is `mysql`);
  - GUI server address;
  - **GUI server port (default 10001)**;
  - access log file (page loads, logins, failed logins and logouts are logged with the client IP);
  - **`SERVER_LOGIN`**: true/false (default false);
  - **`JSON_SERVER_ADDRESS`** / **`JSON_SERVER_PORT`**: where `ct6_db_store` or `ct6_app` is running (default 127.0.0.1:29341, section 23).
- Existing config files gain any new keys automatically when loaded, with MySQL selected and login off.
- `ct6_dash2 -c` validates the backend (`mysql`/`sqlite`, any case) and checks that the SQLite folder exists (`d` = default). After a rejected entry it falls back to the previous value.
- **Files kept next to the config file:**
  - `ct6Dash2Settings.json` (settings version 5): the tariff, EV charging rule, CT roles (grid, EV, solar, battery) and Heat pump tab settings, edited in the GUI (sections 10, 16 and 17). Saving from the Tariff dialog or the Heat pump tab re-reads the file first, so neither overwrites the other's settings. Older files load with the new settings at their defaults;
  - `ct6Dash2.secret` (mode 0600): signs session cookies;
  - `ct6_dash2_sessions/` (mode 0700): NiceGUI's per-browser session data (also holds the remembered display settings when login is off);
  - `ct6Dash2UserPrefs.json`: remembered display settings per user, when login is on (section 20).

## 7. Non-functional requirements
- The GUI thread never blocks on the database or on password checks.
- Several browser clients at once, each with independent state. Settings are shared between clients and saved atomically.
- Reuse the existing kWh and peak-day algorithms so that results match `ct6_dash.py` exactly.
- Unit tests for:
  - `ct6_data.py`;
  - `SQLiteDataSource`, using temporary SQLite files;
  - `HalfHourEnergyCache`;
  - `ct6_dash2_auth.py`;
  - `ct6_tariff.py`;
  - `ct6_heatpump.py`;
  - `ct6_selfuse.py`;
  - the version lookup from an installed entry point.
- Works with NiceGUI 3.15 (the pyproject minimum) and 4.0.
- Works when installed from the wheel (pip/pipx), not only from the source tree.

## 8. Remaining features – agreed order
1. ~~Cost estimates~~ (done, patch 0011 with the EV charging off-peak rule)
2. ~~Live/"Now" tab~~ (done, patch 0003)
3. ~~Daily/monthly energy bar charts~~ (done, patch 0004)
4. ~~CSV export~~ (done, patch 0005)
5. ~~SQLite backend~~ (done, patch 0006)
6. ~~Login~~ (done, patch 0007)
7. ~~Heat pump days tab~~ (done, patch 0015)
8. ~~Solar and battery self-consumption figures~~ (done, patch 0016)
9. ~~Light theme option~~ (done, patch 0019)
10. ~~Data gaps as breaks in plot lines~~ (done, patch 0020)
11. ~~Remembered user settings~~ (done, patch 0021)
12. ~~Period overlay~~ (done, patch 0022)
13. ~~Re-query at finer resolution on zoom~~ (done, patch 0023)
14. **Nothing else is planned.** The user decided (2026-11-23) not to integrate the Octopus API (dispatch slots or Octopus's half-hourly consumption) into this tool.
- **Known minor issue:** on the Energy view at about 1500 px wide, the status text wraps and the page is ~13 px taller than the window (from before patch 0016).

## 9. Verification (2026-11-20/22) and differences from the plan
- **105 unit tests pass:**
  ```
  python3 -m pytest tests
  ```
- **Parity check** on synthetic MySQL data (2 devices, 2 days at 2 s, 62 days at 1 min, 800 days hourly and daily) against the original `ct6_dash_gui` code. Row counts, kWh (total, positive and negative, normal and inverted) at all four resolutions, and the peak-day result all match exactly.
- **Tested in headless Chromium for:**
  - two clients at once with independent tabs;
  - the too-many-rows error;
  - Sec resolution reduced for display;
  - Day resolution over a year;
  - phone width;
  - bad DB credentials, and the DB server being down (a clear error is shown).
- **Patch 0002** was also tested for:
  - the collapsed and open kWh bar;
  - the open state kept across tab changes;
  - the bar hidden on AC Voltage;
  - the page fitting the window with no scrolling;
  - phone width.
- **Patch 0003 (Live tab)** was tested with a feeder writing one row per second to both devices, one of which stopped after 25 s:
  - values refresh every 2 s;
  - the stopped device went amber while the other stayed green;
  - device tabs plot normally after using Live.
- **Patch 0004 (Energy)** was tested for:
  - `period_energy()` matching a Python reference within 0.000005 kWh; a 62-day range takes about 0.2 s;
  - Auto, Day and Month views;
  - polarity flipping the bars;
  - switching back to Power;
  - the kWh table matching the bars.
- **Patch 0005 (CSV)** was tested for:
  - a Today/Min file with 954 rows (the same as the database) and 29 columns, with CT names in the headers;
  - an Energy file whose grid net total matched the kWh table;
  - the too-many-rows and Live-tab messages.
- **Patch 0006 (SQLite)** was tested as follows:
  - **Backend comparison:** every query returned the same results from MySQL and from SQLite copies made the way `ct6_app`'s importer does. The only differences came from MySQL FLOAT/DECIMAL rounding (≤ 0.00001 kWh).
  - **Browser, with a feeder writing to the SQLite files once a second:** every view worked, with no locking errors.
  - **Config:** backend selection through the config file, and the `-c` prompts, work.
- **Patch 0007 (login)** was tested on NiceGUI 4.0 and 3.15:
  - redirects, including a raw request with no cookie (HTTP 307);
  - wrong and correct passwords;
  - sessions surviving a reload and a restart;
  - Log out;
  - users added or removed without a restart;
  - the 5-failure lockout;
  - the open-redirect guard;
  - file permissions (secret 0600, sessions folder 0700);
  - access log entries;
  - with login off, no login page.
- **Patch 0008** was tested by building the wheel, installing it with pipx and running the installed `ct6_dash2`, with and without login. A regression test covers the version lookup.
- **Patch 0011 (costs with EV slots)** was tested as follows:
  - **Unit tests:** 25 tariff tests, including:
    - a charge running past 05:30;
    - a daytime slot making the whole house off-peak;
    - solar charging rejected by the grid-share check;
    - a tiny EV draw ignored;
    - the daily cap outside and inside the window;
    - the cap resetting at midday;
    - settings round trip and old files.
  - **Hand-checked day:** a test day matching the user's report: house 0.3 kW with no solar; Zappi at 7.3 kW 03:00–06:15 plus a 14:00–14:45 slot; grid CT on HOUSE and EV CT on GARAGE; rates 27.5/7/15p and 53.2p/day.
    - **Rule on:** 31.60 kWh off-peak, 4.20 kWh peak, net £3.90, EV 29.20 kWh all off-peak (£2.04), 4 EV-slot half-hours. All match the hand calculation.
    - **Rule off:** net £6.27.
  - **Other checks:**
    - SQLite gives identical figures;
    - the Energy view shows the same costs;
    - the dialog defaults "Valid from" to the earliest data date;
    - the ⓘ tooltip explains the rule.
  - **On the user's real data (2026-11-21):** with the rule on, all Zappi charging (including an evening session 19:00–23:00) was costed off-peak. The remaining peak cost was the rest of the house's daytime grid import, which is correct.
- **Patch 0012** was measured in a 900 px high window: tab bar 72 → 36 px; chart 643 → 679 px with the kWh bar closed, 483 → 519 px open.
- **Patch 0014** was profiled on a year of minute data (525,600 rows per device): `calc_cost` 1.8 s → 0.08 s with identical totals; "Last year" costs 2.0 s on the first read, 0.1–0.2 s on repeat (cached days). Monthly query chunking was tried and dropped: it was slower on the test server (index range scans instead of a table scan).
- **Patch 0015 (Heat pump tab)** was tested as follows:
  - `daily_run_time()` on MySQL matched a Python reference over a year of synthetic heat pump minute data (on-minutes exact, kWh within MySQL DECIMAL rounding); a year takes 0.4 s. A unit test covers SQLite.
  - In the browser: CT choice and Apply, Last year and This month, the monthly table open and closed with the page fitting the window (1500×900 and 1100×800), the per-day CSV download, device tabs still working afterwards, the Tariff dialog keeping the heat pump settings, and the SQLite backend.
- **Patch 0016 (self-consumption)** was tested as follows:
  - **Unit tests (7):** solar + battery, flipped signs giving identical results, the wrong-sign warning, battery only, solar only, empty data, and role round trip / one-role-per-CT check.
  - **Simulated week** (per-minute model: 3 kW-peak solar, 14.8 kWh battery charging from the grid at night and from surplus by day, zero export, evening discharge): the dashboard's figures matched the model's true totals: solar 166.16 kWh, export 96.94, self-consumption 42% (true 41.7%), battery in 31.49 / out 23.11, home 82.88, self-sufficiency 80% (true 79.8%); solar into the battery 26.15 kWh against a true 26.23 (the per-half-hour estimate).
  - In the browser: the third header line and the table, the same figures on every device tab, the dialog's new CT and sign selectors, the page fitting the window with the bar open and closed, and the line hidden when no solar or battery CT is set.
- **Patch 0017** was tested with the user's situation reproduced (solar sign set the wrong way, battery sign wrong): the solar sign was detected correctly, the battery warning appeared over a week, the dialog showed the battery as "Charging plots above 0" with 'Import is positive', choosing "below" fixed it, the night-only range used the 14 days before, and the wording flipped with 'Import is negative'.
- **Patch 0018** was tested by deleting every 28th minute of a simulated week: the line showed "data 96.4% complete", the table and both tooltips showed 96.4% per CT, and the minute-based solar figure dropped from 166.16 to 160.22 kWh while the kWh table still showed 166.16 kWh (it fills gaps).
- **Patch 0019** was tested in the browser: toggling switches the page and all charts (device, Live, Heat pump) without re-reading, the choice survives a reload, a second browser keeps its own theme, and the dialog, tables and summary text are readable in both themes.
- **Patch 0020** was tested with a 5-hour hole in a simulated day: the lines broke there, the status line reported "1 data gap(s) over 5 min shown as breaks", single missing minutes did not break the line, unticking the box joined the lines again, and the choice survived a reload. Unit tests cover the threshold, the marker position (also with Hour steps) and downsampling keeping the markers.
- **Patch 0021** was tested in the browser without login (tab, preset, hand-picked resolution, polarity, plot type, kWh bar and theme restored after a reload; a second browser kept the defaults; Reset restored the defaults) and with login (a second browser logged in as the same user got the same tab, preset and theme; the per-user file held only that user's changes).
- **Patch 0022** was tested in the browser: a day compared with the previous day showed dashed lines in matching colours (including the earlier day's data gap), "kWh (previous)" figures in the table and kWh line, the compared date in the status line, the Energy view note, and the column disappearing when set back to Off. Unit tests cover the offsets (including 29 February and part-day ranges) and the row shift.
- **Patch 0023** was tested in the browser: zooming an Hour plot with the mouse wheel loaded Min data about 0.8 s after the last wheel movement, zooming a Min plot to ~3.5 h loaded Sec data (read in 0.3 s on the test database), the zoom was kept, and with the checkbox off nothing was re-read. Unit tests cover the resolution choice and the merge.
- **Patch 0024** reproduced the user's report with a 30-day Min plot (5 traces × 20,000 points): zooming in now works with no "too large" popup; a zoom where no Sec data exists keeps the Min data and says so.
- Patches 0001–0024 apply in sequence with `git am` on a fresh clone of `master` (edb63e5), and all tests pass there.
- **Differences from the plan:**
  - `--maxpp` refuses large reads, as `ct6_dash` does, instead of downsampling them. Display downsampling uses `--maxdp`.
  - The config file is named `ct6Dash2.cfg` to match `ct6Dash.cfg`.
  - `devices`, `cost`, `selfuse`, `download`, `live` and `heatpump` message types were added.
  - The kWh table is in a collapsed bar above the plot (patch 0002).

## 10. Cost estimates (patches 0011, 0013, 0014)
- **Why this design:** the user's tariff is Intelligent Octopus Go (IOG). Octopus gives cheap-rate slots outside 23:30–05:30 while the car charges under its control. In those half-hours the whole house is billed off-peak, and Octopus bills in half-hours.
  - The first, shelved costing used the fixed window only, so those slots were costed at peak. For example, Zappi charging that ran past 05:30 was costed at peak.
  - With IOG, the Zappi must be in Eco+ mode for Octopus to control it. The user sets the Zappi's solar threshold too high for solar diversion, so daytime EV charging means a slot (or Boost).
- **Naming (patch 0013):** the GUI doesn't name a tariff. Other smart EV tariffs also make the whole house off-peak while the car charges, so the dialog calls it the EV charging rule. IOG is mentioned only as an example in the daily cap tooltip. Code identifiers (`ev_slots_offpeak` etc.) are unchanged, so settings files stay compatible.
- **Settings (Tariff & CT roles dialog, saved in `ct6Dash2Settings.json`):**
  - **Off-peak window:** default 23:30–05:30, on the hour or half hour.
  - **Rate periods:** peak, off-peak and export p/kWh, plus standing charge p/day. Each applies from its "valid from" date. The first period defaults to the earliest data date; added periods default to today.
  - **EV charging rule:** a checkbox, off by default, labelled "All EV charging is at the off-peak rate, and the whole house is off-peak in any half-hour where the EV charges", with:
    - minimum EV kWh per half-hour (default 0.1);
    - minimum share of that energy from the grid (default 50%; 0 = no check);
    - daily EV cap in hours (default 6, as on IOG; 0 = no cap; whole half hours).
  - **Site CT roles:**
    - Grid CT, with its sign: "Import is negative" (the CT6 default) or "Import is positive".
    - EV CT. It may be on a different CT6 device from the grid CT. It's required when the EV charging rule is on.
    - Solar CT and Battery CT, with their signs (section 17).
    - A CT can have only one role.
  - Version 1/2 settings files load with the rule off.
- **Calculation (whole site, independent of the display polarity):**
  - **Data:** the grid and EV CTs' minute data, totalled per half-hour. EV energy per half-hour is the size of its net energy, so the CT orientation doesn't matter.
  - **Off-peak half-hours:** a half-hour is off-peak if it starts inside the window, or, with the rule on, if it's an EV slot. An EV slot is a half-hour outside the window where:
    - the EV used at least the minimum kWh; and
    - grid import is at least the minimum share of the EV energy.
  - **Daily cap:**
    - EV charging half-hours (inside or outside the window, meeting the rule's tests) are counted per charging day, from midday to midday.
    - Beyond the cap, a half-hour outside the window isn't a slot, and inside the window only the EV's energy is costed at peak, while the rest of the house stays off-peak. This is as IOG bills.
  - **Days before the first rate period** are left out of every figure, kWh and £. The cost line then starts with "⚠ Only N of M days costed (no rate before …)".
  - **Standing charge:** added for each day in the range up to today that has a rate.
  - **Net** = import + standing − export.
  - **Performance (patch 0014):** the off-peak window times are parsed once (`lru_cache`), and `HalfHourEnergyCache` keeps the half-hour energy of completed days in memory (shared by all clients, cleared on restart); today is always re-read.
- **Display:**
  - **Cost line**, visible while the bar is collapsed: import (peak · off-peak), export, standing charge, net and the EV cost. These are whole-site grid figures, not the current tab's CTs. It shows "Calculating costs..." while they are worked out.
  - **Status line** shows the cost time separately, e.g. "(8760 rows, DB read 0.2 s, costs 2.0 s)".
  - **Breakdown table:** kWh and £ for:
    - peak import;
    - off-peak import;
    - export;
    - standing charge (days);
    - net;
    - the EV (peak / off-peak kWh);
    - with the rule on, the number of EV slot half-hours (always shown, even when 0), and of half-hours over the cap if any.
  - **Where:** costs are shown on the Power, Power Factor and Energy views.
  - **ⓘ tooltip:** explains how off-peak was decided for the current settings.
  - **Problems:** the cost line explains what's missing (grid CT, rates, the EV CT for the rule, or a device not found).
- **Known limits:**
  - EV charging the supplier bills at peak (e.g. a manual Boost) is treated as off-peak.
  - A scheduled slot in which the car drew less than the minimum isn't detected.
  - Data outages count as zero energy.
  - CT readings differ slightly from the billing meter.
  - Costs use minute data, so they can differ slightly from the kWh table when it uses Hour or Day data.
  - **Check a week or two against the Octopus app or bill.**
- **Octopus API:** not to be integrated (user's decision, 2026-11-23); costs rely on the EV charging rule.

## 11. Live tab (patch 0003)
- **One Live tab, first in the tab bar, with a card per CT6 device.** Each card shows:
  - the device name, with a status dot: green when the last data is under 10 s old, amber under 60 s, red otherwise;
  - the time since the last data;
  - AC volts, frequency, board temperature and WiFi RSSI;
  - each named CT's current kW, using the polarity setting;
  - a rolling 15-minute chart.
- When a device is offline (red), its values show "–".
- **Refreshes every 2 s, and only while the Live tab is shown.**
  - The first refresh reads the last 15 minutes; later refreshes read only newer rows.
  - Rows older than 15 minutes are dropped.
- On the SQLite backend, live data requires `ct6_app` to be running.

## 12. Energy plot (patch 0004)
- **"Energy" plot type:** kWh bars per CT, one per day for ranges up to 62 days, else per month (Auto). Day or Month override the choice.
- **Bars:** positive above zero and negative below, following the polarity setting. Each CT is one legend entry and keeps its line-plot colour.
- **Data:** totals come from the minute table in SQL. `ct6_db_store` never prunes the minute table, so Energy covers the full history.
- **kWh table, costs and self-consumption** come from the same data. Presets keep the Energy view.

## 13. CSV export (patch 0005)
- **"Download CSV"** saves the selected device's data for the selected dates and resolution: every column, values as stored, with CT names in the headers (e.g. `CT1_ACT_WATTS (Grid)`). The `--maxpp` limit applies.
- **On the Energy view** it saves the bar figures: positive, negative and net kWh per CT, per day or month, with the stored sign.
- **On the Heat pump tab** it saves the per-day heat pump detail (section 16).
- **Filename:** `<device name>_<start>_<stop>_<label>.csv`.
- The file is built in a worker thread. On the Live tab, the button asks you to select a device or Heat pump tab.

## 14. SQLite backend (patch 0006)
- **What it reads:** `ct6_app`'s `<HW_ASSY>.db` files, one per CT6 device, including files from its MySQL importer. The tables match MySQL, plus `UNIT_NAME`. Every feature works on either backend.
- **Device discovery:**
  - A file is a device if it holds `CT6_META` and `CT6_SENSOR`; others are skipped.
  - The tab name is `UNIT_NAME`, or the file name if that's empty. Duplicate names get the file name added.
- **Timestamps:** stored as text by `ct6_app`. Query bounds are passed as matching text, and values are parsed back to datetimes.
- **Access:** files are opened read-only, with a 10 s busy timeout. Each worker thread has its own connections.
- **Choosing it:** `DB_BACKEND`/`SQLITE_DB_PATH` in the config, or `--sqlite PATH`.

## 15. Login (patch 0007)
- **Turning it on:** `SERVER_LOGIN` (default off). When it's off, there's no login page.
- **Users** are the `ct6_dash` users in `ct6_dash_mgr`'s argon2-hashed credentials file, checked with p3lib's `CredentialsHasher`.
  - The file is re-read when it changes, so users added or removed take effect without a restart, and removed users' sessions end.
  - If login is on but there are no users, `ct6_dash2` refuses to start.
- **What's protected:** every page except `/login`, `/favicon.ico` and NiceGUI's own assets. Requests without a session are redirected (307) to `/login?redirect_to=…`, and only local redirect targets are allowed.
- **Sessions:**
  - Stored in `app.storage.user`, server side.
  - They last 30 days or until Log out.
  - The secret is in `ct6Dash2.secret`, so logins survive a restart.
- **Brute-force protection:** a 1 s delay per failure. 5 failures from one address within 5 minutes lock it out for 5 minutes. Lockouts are held in memory, and behind a reverse proxy every client shares the proxy's address.
- **Audit:** logins, failures and logouts go to the access log and the app log.
- **No HTTPS:** use a VPN or an HTTPS reverse proxy outside the LAN.

## 16. Heat pump tab (patch 0015)
- **Based on `ct6_heatpump_days.py`**, which is left unchanged. A day is an on day when the heat pump CT ran at or above a power threshold for at least a minimum run-time that day. On days in the cooling months count as cooling, other months as heating. Day classification reuses that tool's `classifyDays()`.
- **Difference from the CLI tool:** the tab uses the minute table (1-minute averages written by `ct6_db_store`) instead of the ~1 per second `CT6_SENSOR` table, which took 350–500 s per month in the CLI tool.
  - A minute counts as running when its average |power| is at or above the threshold; run-time is the number of such minutes.
  - Missing minutes (device offline) aren't counted, so no LAG gap capping is needed and it works on MySQL of any version and on SQLite.
  - A year takes well under a second. Peak watts is the highest minute average, and "samples" is the minutes with data.
- **Placement:** a "Heat pump" tab (thermostat icon) after the device tabs. It uses the sidebar dates and presets; Update re-reads it.
- **Settings row** (saved in `ct6Dash2Settings.json` under `heatpump`, shared by all clients, applied with the **Apply** button):
  - Heat pump CT (any device · CT; a saved CT that isn't found is listed as "(not found)");
  - On at (W), default 100;
  - Min run/day (min), default 10;
  - Cooling months, default May–September;
  - an ⓘ help tooltip.
- **Summary bar** (collapsible, collapsed by default): one line with on days of days with data (heating · cooling), run hours, and kWh (heating · cooling). Opened, it shows a monthly table: month, mode, days with data, on days, run hours, kWh.
- **Chart:** one bar per day of run hours, coloured Heating (red), Cooling (blue) or Below min run (grey), plus the day's kWh as a line on a right-hand axis. Every day in the range has a category, so gaps show as missing bars. The chart height fits the window with the table open or closed.
- **Download CSV** on this tab saves the per-day detail: `date, on_minutes, peak_watts, samples, on, mode` (as the CLI tool's `--csv`) plus `kwh`, named `<device>_<CT name>_<start>_<stop>_HeatPumpDays.csv`.

## 17. Solar and battery self-consumption (patch 0016)
- **User's setup (for context):** SMA solar inverter (3.68 kW) and a Solis AC-coupled battery (14.8 kWh, zero export). The battery is **never charged from solar**: it is charged from the grid overnight on the cheap rate, and as much solar as possible is exported (IOG). The user's solar CT reads generation as positive and the battery CT reads charging as negative (stored values); with 'Import is positive' the plot shows solar below 0 and charging above 0.
- **CT roles (Tariff & CT roles dialog, optional):**
  - Solar CT, with "Solar generation": **Detect automatically** (default, patch 0017), "Generation plots above 0" or "Generation plots below 0";
  - Battery CT, with "Battery charging": "Charging plots above 0" or "Charging plots below 0";
  - the above/below wording is as the plot shows it with the sidebar's **current** polarity (noted under the selectors); the stored settings are the raw signs (`solar_sign_auto`, `solar_gen_negative`, `battery_charge_negative`), converted when the dialog opens and saves;
  - each on any CT6 device; the grid CT is required.
- **Why plot-relative (patch 0017):** the first version asked for the raw stored sign, which looked backwards against the plot ('Import is positive' flips every CT on the plot, and the user's solar and battery clamps face the other way to the grid clamp).
- **Solar sign detection:** generation is the direction with more energy over the selected range (generation is far larger than inverter standby). If the range has less than 1 kWh either way (e.g. a night), the 14 days before it are used; if that fails too, the stored manual sign is used.
- **Battery sign check:** the battery can't be detected (an evening is all discharge), so over 7 or more days with data, out more than 5% above in gives "⚠ Check the battery CT sign (more out than in)".
- **Calculation (`ct6_selfuse.calc_self_use`, whole site, per half-hour from the cached half-hour energy):**
  - import I and export E from the grid CT, generation S from the solar CT, charge C and discharge D from the battery CT. Positive and negative minutes are summed separately, so these are true totals.
  - Home use H = I − E + S + D − C (everything except the battery, so it includes the EV, Eddi etc.).
  - Solar used on site U = S − E (export is treated as solar surplus, since the battery is zero-export).
  - Solar into the battery = min(C, max(0, U − H)) (solar serves the home first). This split is an **estimate** per half-hour; everything else is exact for the CT readings.
  - Battery from the grid = C − solar into the battery; home from solar = U − solar into the battery; home from the battery = D; home from the grid = I − battery from the grid.
  - Self-consumption = U ÷ S.
  - **Home use % from solar** (patch 0017) = (home from solar + D × solar share of the battery's charge) ÷ H, so grid-charged battery energy counts as grid. For the user (battery charged only from the grid) the battery adds nothing to it. With no solar CT, the % is the share from the battery.
- **Display:**
  - **☀ header line** (only when a solar or battery CT is set): "Solar X kWh, N% used on site · Battery in X · out Y kWh · Home X kWh, N% from solar". Same on every tab, with an ⓘ tooltip giving the definitions.
  - **Solar & battery table** in the open bar (kWh and %): solar generated (% used), used in the home, charged into the battery, exported; battery charged, from solar (estimate), from the grid (estimate); battery discharged (% of in); home use (% from solar), from solar, from the battery, from the grid. Rows are left out if their CT isn't set.
  - **Sign checks:** with a manual solar sign, if the solar CT reads more in the consumption direction than generation, the line starts with "⚠ Check the solar CT sign"; the battery check is above.
  - Shown on the Power, Power Factor and Energy views, after the costs.
- **Data coverage (patch 0018):**
  - **Why:** the user saw solar generation of 4,670 kWh in the kWh table but 4,500 kWh in the solar & battery figures. The figures and costs sum minute rows, so a missing minute counts as zero; the kWh table (as `ct6_dash`'s `_calcKWH`) multiplies each reading by the time since the previous one at any resolution, so a gap is filled by the reading after it. The difference (~3.6%) matches minutes missing from the minute table.
  - Coverage per CT = minute rows ÷ minutes in the range, counted from the device's first data and up to now.
  - The ☀ line adds "data N% complete" (the lowest CT) when any CT is below 99%; the Solar & battery table lists "Minutes with data" per CT; the ⓘ tooltip gives the figures and explains the difference. The cost tooltip gives the grid CT's coverage.

## 18. Light theme (patch 0019)
- **Header button:** a sun icon (on the dark theme) switches to the light theme; a moon icon switches back. Tooltip "Light theme" / "Dark theme".
- **Remembered** with the other display settings (section 20); the login page uses the last choice made in that browser. Other browsers keep their own theme. The default is dark.
- **Charts** are re-coloured in place (`_apply_chart_theme`: text, legend, axis labels and names, grid lines, toolbox icons, zoom slider text) without re-reading data; charts built later use the current theme.
- **Text colours:** secondary text uses CSS classes `ct6-sub` and `ct6-sum` with light-theme variants instead of fixed Quasar greys; `text-warning` is darkened (#b26a00) on the light theme for contrast. Tables, cards and dialogs follow Quasar's dark/light mode.

## 19. Data gaps as breaks (patch 0020)
- **What:** where readings are missing, the plot line is broken instead of joining the readings either side with a straight line. All time-series plot types (Power, Power Factor, AC Voltage, AC Frequency, Temperature, WiFi RSSI); not the Energy bars or the Live tab.
- **Gap threshold** (`gap_threshold`): the larger of 5 × the median interval between the rows read and a floor per resolution: 1 min (Sec), 5 min (Min), 3 h (Hour), 3 days (Day). So a single missing minute doesn't break a Min plot.
- **How:** `build_series(..., gap_secs)` adds an `[x, None]` point in the middle of each gap (after the Hour/Day step points); ECharts doesn't connect nulls. `downsample_minmax` always keeps these markers.
- **Status line:** "N data gap(s) over <threshold> shown as breaks." when there are any.
- **Sidebar checkbox** "Show data gaps as breaks" (with a help tooltip), on by default, remembered with the other display settings (section 20); changing it re-reads the selected tab.
- kWh figures are not affected (the kWh table still fills gaps, section 17).

## 20. Remembered display settings (patch 0021)
- **What is remembered:** the selected tab (device, Live or Heat pump), the last date preset clicked, a resolution chosen by hand after it, power type, polarity, the period overlay choice, "Load finer data when zoomed in", the last plot type selected on a device tab (applied to every device tab), the Energy Auto/Day/Month choice, whether the kWh bar and the Heat pump summary bar are open, "Show data gaps as breaks", and the theme. Dates typed by hand are not remembered.
- **Where:** without login, per browser in `app.storage.user` (keys prefixed `pref_`; the cookie-signing secret is always created, so this always works). With login, per user in `ct6Dash2UserPrefs.json` next to the config (atomic writes, thread safe), so they follow the user to any browser.
- **On page load:** the remembered tab, plot type and bucket are set, then the remembered preset is applied again with its dates relative to today (Today by default, as before) and the remembered hand-picked resolution, if any; clicking a preset clears the hand-picked resolution. Polarity falls back to the `--negative` option when nothing is remembered.
- Settings changed by the code itself (e.g. a preset setting the resolution) aren't remembered as the user's choice.
- **Sidebar:** a note saying where settings are remembered ("in this browser" / "for your login") and a **Reset display settings** button that forgets them and reloads the page.
- Shared settings (tariff, CT roles, heat pump settings) are unchanged: they stay in `ct6Dash2Settings.json` for everyone.

## 21. Period overlay (patch 0022)
- **Sidebar "Compare with"** (with a help tooltip, remembered with the display settings): Off (default), Previous period, Week before, Year before.
- **Offsets** (`compare_offset`): Previous period = the selected range's length rounded up to whole days (Today → yesterday, This week → last week, a few hours → the same hours the day before); Week before = 7 days; Year before = the same dates a year earlier (29 Feb → 28 Feb).
- **Reading:** the earlier period is read at the same resolution with the same `--maxpp` check, then its timestamps are moved forward by the offset (`shift_rows`) so it lines up with the selected period. Gap breaks and downsampling apply to it too.
- **Plot:** every time-series plot type gets one extra series per trace, named e.g. "Grid (previous)", drawn dashed, thinner and 60% opaque in the same colour as its CT (line series now have explicit colours from `PALETTE`). The legend toggles each separately; it now pages instead of running under the toolbox.
- **kWh:** the kWh table shows a "kWh (previous)" (etc.) column with the earlier period's total kWh per CT, only while comparing; the kWh header line shows them in brackets. Costs and the solar & battery figures stay for the selected period only.
- **Status line:** "Compared with <date> – <date>." ("(no data)" if the earlier period is empty).
- **Energy view:** not overlaid; the status line says so.

## 22. Finer data when zoomed in (patch 0023)
- **Why opt-out:** the user was unsure whether the extra reads would hurt responsiveness, so it is cheap by design and can be switched off.
- **Trigger:** any zoom or pan on a device tab's time-series plot (mouse wheel, slider or box zoom; ECharts `datazoom` event). It runs 0.7 s after the last event (debounced), so dragging or scrolling doesn't fire repeated reads.
- **Window:** the visible part, from the dataZoom start/end percentages (fetched with a small `run_javascript` call; patch 0024 replaced `getOption()`, which sent every data point back and exceeded NiceGUI's 1 MB browser-to-server message limit on big plots) of the plotted data's extent (independent of the browser's time zone), plus 10% of the span on each side to allow some panning.
- **Resolution** (`zoom_resolution`): Sec for a span up to 6 h, Min up to 14 days, Hour up to 800 days, else Day; only used if finer than the resolution the plot was read at. The `--maxpp` check applies ("Zoom in further for … data").
- **Threading:** its own thread and `zoom_id` counter (like the Live tab), so it never disables the controls; a new plot read or a newer zoom supersedes it, and stale results are dropped (also checked against the main job ID).
- **Display** (`merge_points`): the finer points replace the plot's own points inside the window (main traces only; a comparison overlay stays as read); points outside stay as read, so zooming out still shows the whole period. The zoom percentages are re-applied so the view doesn't jump. Gap breaks and min/max downsampling apply. Each new zoom merges from the original data again.
- **No finer data** (e.g. per-second data no longer kept for those dates): the plotted data is kept and the status line says "No <res> data for the zoomed-in part; showing <res> data." (patch 0024).
- **Status line:** "Loading <res> data for the zoomed-in part..." then "Zoomed in: showing <res> data for <from> – <to> (read in N s)."
- **Sidebar checkbox** "Load finer data when zoomed in" (help tooltip), on by default, remembered with the display settings.
- kWh, costs and the solar & battery figures still cover the whole selected period.

## 23. Raw JSON (patch 0026)
- **Why this design:** the raw JSON isn't stored in the database, and `ct6_dash2` must not poll the CT6 units itself: in the firmware each AYT reply restarts the unit's averaging, so a second poller would take readings away from the collector. The user suggested having a second `ct6_db_store` instance print what the running one receives.
- **Collector side** (`ct6_db_store` and `ct6_app`): a TCP server sends each message received to every connected client, one JSON object per line (as sent by the unit, plus `RX_TIME_SECS`). Config `JSON_SERVER_ADDRESS` (default 127.0.0.1, i.e. this machine only; there is no login) and `JSON_SERVER_PORT` (default 29341, 0 = off).
  - It never blocks data collection: one thread and a 50-message queue per client, dropping the oldest; at most 20 clients; if the port can't be opened it warns once and keeps retrying.
- **`ct6_db_store --json` / `ct6_app --json`:** print the messages to stdout until CTRL C; everything else goes to stderr. On a terminal the JSON is indented to be easy to read; piped or redirected, it's one message per line (patch 0028). Doesn't use the lock file, database or CT6 units. Waits for the collector and reconnects.
- **`ct6_dash2`:** a JSON button on each Live tab card opens a window with that device's latest message (refreshed every second), its age, Pause and Copy. Devices are matched by `UNIT_NAME`, then `ASSY`. One connection is shared by all browsers and closed 10 s after the last window is closed.
- **Tested** with simulated units, MariaDB and `ct6_app`'s SQLite, and in Chrome over plain HTTP by IP address (Copy avoids `navigator.clipboard`, which needs HTTPS). Not tested with real CT6 units.
- **Known issue, not changed:** `_updateMetaTable()` in `ct6_db_store` uses one 60 s timer for all devices, so with several units a unit's CT names may be slow to appear or update.

## 24. Peak day by time of day (patch 0027)
- **Time of day:** All day (default), Outside off-peak, or From / to (half-hour steps).
  - Outside off-peak uses the window in Tariff & CT roles. If the EV charging rule is on, it also leaves out the cheap EV half-hours outside the window (`classify_ev_slots`, as the costs). If the grid or EV CT is missing it says they weren't left out.
  - If To is before From, the period runs past midnight and counts for the day it starts on.
- **Energy:** Net (default, largest in either direction), Import or Export. Import is a negative stored value, except on a grid CT set as "Import is positive".
- **All day with Net** uses the original hour-table calculation, so its results are unchanged. Everything else uses half-hour energy from the minute table, over whole days from the start date to the stop date.
- **Incomplete days** are ignored: every half-hour searched needs at least 15 minutes of data. Shorter gaps are filled with that half-hour's average. Only the searched part of the day matters.
- **kWh / kW** (patch 0029, default kWh): kW finds the highest one-minute average power, with its date and time, for the same time of day and Net / Import / Export choices. Wanted for sizing a second house battery and its inverter.
  - `half_hour_power()` gets the min/max of the minute table per half-hour in SQL, then the winning half-hour's minute rows give the exact minute. No day is ignored for missing data.
  - With Outside off-peak and the EV rule on, half-hours next to a cheap EV slot are also left out if the EV drew any power in them, so a charge that overruns its slot isn't found as the peak.
- The choices are remembered with the display settings.
- **Tested** in Chrome on 49 days of simulated data; all six window results matched an independent calculation. 123 unit tests pass.
