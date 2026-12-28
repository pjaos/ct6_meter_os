#!/usr/bin/env python3
"""@brief Backend independent CT6 dashboard data logic.

   Nothing in this module touches a database or a GUI so that it can be shared
   by ct6_dash2 (NiceGUI) and any other front end, and unit tested on its own.
   The algorithms (date presets, kWh calculation, peak day search) mirror those
   in ct6_dash_gui.py / gui_base.py so results match ct6_dash."""

import calendar
import csv
import io
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from enum import Enum

from dateutil.relativedelta import relativedelta

from lib.base_constants import BaseConstants

SENSOR_COUNT = 6
TIMESTAMP = BaseConstants.TIMESTAMP
X_FORMAT = "%Y-%m-%d %H:%M:%S"
HOURS_PER_DAY = 24


class Resolution(Enum):
    """@brief The plot resolutions. The value is the label shown to the user."""
    SEC = "Sec"
    MIN = "Min"
    HOUR = "Hour"
    DAY = "Day"

    @property
    def table_name(self):
        """@return The name of the database table holding data at this resolution."""
        return {Resolution.SEC: BaseConstants.MAX_RES_DB_DATA_TABLE_NAME,
                Resolution.MIN: BaseConstants.MINUTE_RES_DB_DATA_TABLE_NAME,
                Resolution.HOUR: BaseConstants.HOUR_RES_DB_DATA_TABLE_NAME,
                Resolution.DAY: BaseConstants.DAY_RES_DB_DATA_TABLE_NAME}[self]


class PowerType(Enum):
    ACTIVE = "Active"
    REACTIVE = "Reactive"
    APPARENT = "Apparent"


class Polarity(Enum):
    IMPORT_POSITIVE = "Import is positive"
    IMPORT_NEGATIVE = "Import is negative"


class Compare(Enum):
    """@brief Period overlay: what to draw over the selected period for comparison."""
    OFF = "Off"
    PREVIOUS = "Previous period"
    WEEK = "Week before"
    YEAR = "Year before"


def compare_offset(compare, start_dt, stop_dt):
    """@brief How far back the comparison period is.
       @param compare A Compare value.
       @return (timedelta, short label) or (None, "") if off. The comparison period is
               start_dt - offset .. stop_dt - offset; its readings are plotted offset later
               so they line up with the selected period.
               PREVIOUS: the range length rounded up to whole days (so Today compares with
               yesterday, This week with last week). YEAR: the same dates a year earlier
               (29 Feb compares with 28 Feb)."""
    if compare == Compare.PREVIOUS:
        days = max(1, -(-int((stop_dt - start_dt).total_seconds()) // 86400))
        return timedelta(days=days), "previous"
    if compare == Compare.WEEK:
        return timedelta(days=7), "week before"
    if compare == Compare.YEAR:
        try:
            year_before = start_dt.replace(year=start_dt.year - 1)
        except ValueError:          # 29 February
            year_before = start_dt.replace(year=start_dt.year - 1, day=28)
        return start_dt - year_before, "year before"
    return None, ""


def shift_rows(rows, offset):
    """@return Copies of the rows with TIMESTAMP moved later by offset (for the comparison overlay)."""
    out = []
    for r in rows:
        c = dict(r)
        c[TIMESTAMP] = r[TIMESTAMP] + offset
        out.append(c)
    return out


class PlotType(Enum):
    """@brief The things that can be plotted. The value is the label shown to the user."""
    POWER = "Power"
    POWER_FACTOR = "Power Factor"
    AC_VOLTS = "AC Voltage"
    AC_FREQ = "AC Frequency"
    TEMPERATURE = "Temperature"
    RSSI = "WiFi RSSI"
    ENERGY = "Energy"

    @property
    def is_per_ct(self):
        """@return True if this plot has one trace per CT port."""
        return self in (PlotType.POWER, PlotType.POWER_FACTOR)

    @property
    def single_field(self):
        """@return The DB column for single trace plots, else None."""
        return {PlotType.AC_VOLTS: BaseConstants.VOLTAGE,
                PlotType.AC_FREQ: BaseConstants.FREQUENCY,
                PlotType.TEMPERATURE: BaseConstants.TEMPERATURE,
                PlotType.RSSI: BaseConstants.RSSI_DBM}.get(self)

    def y_axis_label(self, power_type=PowerType.ACTIVE):
        """@return The Y axis label for this plot."""
        if self == PlotType.ENERGY:
            return "kWh"
        if self == PlotType.POWER:
            return "kW" if power_type == PowerType.ACTIVE else "kVA"
        return {PlotType.POWER_FACTOR: "Power Factor",
                PlotType.AC_VOLTS: "Volts",
                PlotType.AC_FREQ: "Hz",
                PlotType.TEMPERATURE: "°C",
                PlotType.RSSI: "dBm"}[self]

    def single_trace_name(self):
        return {PlotType.AC_VOLTS: "AC Voltage",
                PlotType.AC_FREQ: "AC Frequency",
                PlotType.TEMPERATURE: "CT6 device Temperature",
                PlotType.RSSI: "WiFi RSSI"}.get(self)


def act_watts_field(ct_number):
    """@param ct_number 1-6
       @return The active power DB column for the CT port."""
    return f"CT{ct_number}_ACT_WATTS"


def ct_field(ct_number, plot_type, power_type=PowerType.ACTIVE):
    """@brief Get the DB column to plot for a CT port.
       @param ct_number 1-6
       @param plot_type PlotType.POWER or PlotType.POWER_FACTOR
       @param power_type The PowerType (POWER plots only).
       @return The column name."""
    if plot_type == PlotType.POWER_FACTOR:
        return f"CT{ct_number}_PF"
    return {PowerType.ACTIVE: f"CT{ct_number}_ACT_WATTS",
            PowerType.REACTIVE: f"CT{ct_number}_REACT_WATTS",
            PowerType.APPARENT: f"CT{ct_number}_APP_WATTS"}[power_type]


@dataclass
class DeviceInfo:
    """@brief Details of a single CT6 device (one MySQL database or one SQLite file)."""
    device_id: str          # Unique key used by the data source (DB name or file path)
    name: str               # Name shown on the tab
    ct_names: tuple = field(default_factory=lambda: ("",) * SENSOR_COUNT)
    hw_assy: str = ""
    first_date: object = None   # Date of the earliest data (or None if unknown)

    def active_cts(self):
        """@return A list of (ct_number, name) for CT ports that have a name."""
        return [(i + 1, n) for i, n in enumerate(self.ct_names) if n]

    @staticmethod
    def from_meta_row(device_id, name, meta_row):
        """@brief Build from a CT6_META table row dict."""
        meta_row = meta_row or {}
        ct_names = tuple((meta_row.get(f"CT{i}_NAME") or "") for i in range(1, SENSOR_COUNT + 1))
        return DeviceInfo(device_id, name, ct_names, meta_row.get(BaseConstants.HW_ASSY) or "")


# ---------------------------------------------------------------- date/time

@dataclass
class DateRange:
    """@brief The values shown in the date/time controls."""
    start_date: date
    start_time: str
    stop_date: date
    stop_time: str
    resolution: Resolution


PRESETS = ("Today", "Yesterday", "This week", "Last week",
           "This month", "Last month", "This year", "Last year")


def preset_range(preset, now=None):
    """@brief Get the date range for one of the PRESETS (as ct6_dash's preset buttons).
       @param preset One of PRESETS.
       @param now The current local datetime (for testing).
       @return A DateRange."""
    now = now or datetime.now()
    today = now.date()
    if preset == "Today":
        return DateRange(today, "00:00", today, "23:59", Resolution.MIN)
    if preset == "Yesterday":
        y = today - timedelta(days=1)
        return DateRange(y, "00:00", y, "23:59", Resolution.MIN)
    if preset in ("This week", "Last week"):
        start = today - timedelta(days=today.weekday() + (7 if preset == "Last week" else 0))
        return DateRange(start, "00:00", start + timedelta(days=6), "23:59", Resolution.MIN)
    if preset == "This month":
        last = calendar.monthrange(today.year, today.month)[1]
        return DateRange(today.replace(day=1), "00:00", today.replace(day=last), "23:59", Resolution.HOUR)
    if preset == "Last month":
        first_this = today.replace(day=1)
        return DateRange(first_this - relativedelta(months=1), "00:00",
                         first_this - timedelta(days=1), "23:59", Resolution.HOUR)
    if preset in ("This year", "Last year"):
        year = today.year - (1 if preset == "Last year" else 0)
        return DateRange(date(year, 1, 1), "00:00", date(year, 12, 31), "23:59", Resolution.HOUR)
    raise ValueError(f"Unknown preset: {preset}")


def parse_start_stop(start_date, start_time, stop_date, stop_time):
    """@brief Convert the date/time control values to datetimes.
       @param start_date A date or ISO format date string.
       @param start_time HH:MM
       @param stop_date A date or ISO format date string.
       @param stop_time HH:MM
       @return (start_datetime, stop_datetime). The stop time includes the whole of the stop minute.
       @raise ValueError if the values are invalid or stop is not after start."""
    def _dt(d, t, label):
        try:
            d = d if isinstance(d, date) else date.fromisoformat(str(d).strip())
            hm = datetime.strptime(str(t).strip(), "%H:%M")
        except (ValueError, TypeError):
            raise ValueError(f"The {label} date/time is not correct.")
        return datetime(d.year, d.month, d.day, hm.hour, hm.minute)

    start_dt = _dt(start_date, start_time, "start")
    stop_dt = _dt(stop_date, stop_time, "stop").replace(second=59, microsecond=999999)
    if start_dt >= stop_dt:
        raise ValueError("Stop must be after the start date.")
    return start_dt, stop_dt


# ---------------------------------------------------------------- plotting

def _x(ts):
    return ts.strftime(X_FORMAT)


# Smallest gap (seconds) shown as a break in the plot line, per resolution. The actual
# threshold is the larger of this and GAP_MEDIAN_FACTOR x the typical reading interval.
GAP_FLOOR_SECS = {"Sec": 60, "Min": 5 * 60, "Hour": 3 * 3600, "Day": 3 * 86400}
GAP_MEDIAN_FACTOR = 5


def gap_threshold(rows, resolution):
    """@brief The time between readings above which the plot line is broken.
       @param rows The DB rows (dicts with a TIMESTAMP datetime), oldest first.
       @param resolution The Resolution.
       @return Seconds."""
    floor = GAP_FLOOR_SECS.get(resolution.value, 300)
    times = [r[TIMESTAMP] for r in rows]
    if len(times) < 3:
        return floor
    steps = sorted((b - a).total_seconds() for a, b in zip(times, times[1:]))
    median = steps[len(steps) // 2]
    return max(floor, GAP_MEDIAN_FACTOR * median)


def count_gaps(rows, gap_secs):
    """@return The number of gaps longer than gap_secs between consecutive rows."""
    times = [r[TIMESTAMP] for r in rows]
    return sum(1 for a, b in zip(times, times[1:]) if (b - a).total_seconds() > gap_secs)


def build_series(rows, column, resolution, invert=False, is_power=True, gap_secs=None):
    """@brief Build the [x, y] points for one trace (as ct6_dash's _addToPlot()).
       @param rows The DB rows (dicts with a TIMESTAMP datetime).
       @param column The DB column to plot.
       @param resolution The Resolution. HOUR/DAY data gets a second point at the
              end of each period so the plot is stepped.
       @param invert If True negate the values (power plots only).
       @param is_power True for power columns (W → kW, may be inverted).
              False for PF (abs value) and single field plots (raw value).
       @param gap_secs If set, a [x, None] point is added in the middle of each gap longer than
              this between readings, so the plot line is broken there (ECharts connectNulls off).
       @return A list of [x_string, y] points."""
    points = []
    last_ts = None
    for row in rows:
        ts = row[TIMESTAMP]
        value = row.get(column)
        if value is None:
            continue
        if gap_secs is not None and last_ts is not None and (ts - last_ts).total_seconds() > gap_secs:
            points.append([_x(last_ts + (ts - last_ts) / 2), None])
        last_ts = ts
        if is_power:
            value = (-value if invert else value) / 1000.0
        y = round(value, 4)
        points.append([_x(ts), y])
        if resolution == Resolution.HOUR:
            points.append([_x(ts.replace(minute=59, second=59)), y])
        elif resolution == Resolution.DAY:
            points.append([_x(ts.replace(hour=23, minute=59, second=59)), y])
    return points


# Zoom refinement: the finest resolution used for a zoomed-in span (seconds) of at most this.
ZOOM_RESOLUTION_LIMITS = [(Resolution.SEC, 6 * 3600), (Resolution.MIN, 14 * 86400), (Resolution.HOUR, 800 * 86400)]
RESOLUTION_ORDER = [Resolution.SEC, Resolution.MIN, Resolution.HOUR, Resolution.DAY]


def zoom_resolution(span_secs, current):
    """@brief The resolution to re-read a zoomed-in time span at.
       @param span_secs The visible span in seconds.
       @param current The Resolution the plot was read at.
       @return A finer Resolution than current, or None if current is already fine enough."""
    for res, limit in ZOOM_RESOLUTION_LIMITS:
        if span_secs <= limit:
            break
    else:
        res = Resolution.DAY
    return res if RESOLUTION_ORDER.index(res) < RESOLUTION_ORDER.index(current) else None


def merge_points(base, fine, x0, x1):
    """@brief Replace the base points between x0 and x1 (x strings, inclusive) with the finer points.
       @return The merged list of [x, y] points."""
    before = [p for p in base if p[0] < x0]
    after = [p for p in base if p[0] > x1]
    inside = [p for p in fine if x0 <= p[0] <= x1]
    return before + inside + after


def downsample_minmax(points, max_points):
    """@brief Reduce the number of points sent to the browser while keeping peaks.
              The points are split into buckets and the min and max of each bucket
              are kept (in time order).
              Gap markers ([x, None]) are always kept so line breaks survive.
       @param points A list of [x, y] points.
       @param max_points The maximum number of points to return (>= 4), plus any gap markers.
       @return The (possibly reduced) list of points."""
    n = len(points)
    if max_points is None or max_points <= 0 or n <= max_points:
        return points
    max_points = max(4, max_points)
    bucket_count = max_points // 2
    out = []
    for b in range(bucket_count):
        lo = b * n // bucket_count
        hi = (b + 1) * n // bucket_count
        if hi <= lo:
            continue
        bucket = points[lo:hi]
        keep = {i for i, pt in enumerate(bucket) if pt[1] is None}
        values = [i for i, pt in enumerate(bucket) if pt[1] is not None]
        if values:
            keep.add(min(values, key=lambda i: bucket[i][1]))
            keep.add(max(values, key=lambda i: bucket[i][1]))
        for i in sorted(keep):
            out.append(bucket[i])
    return out


# ---------------------------------------------------------------- energy bars

class EnergyBucket(Enum):
    AUTO = "Auto"
    DAY = "Day"
    MONTH = "Month"


ENERGY_AUTO_MAX_DAYS = 62


def choose_bucket(bucket, start_dt, stop_dt):
    """@brief Resolve EnergyBucket.AUTO: one bar per day up to ENERGY_AUTO_MAX_DAYS days, else per month.
       @return EnergyBucket.DAY or EnergyBucket.MONTH."""
    if bucket != EnergyBucket.AUTO:
        return bucket
    days = (stop_dt.date() - start_dt.date()).days + 1
    return EnergyBucket.DAY if days <= ENERGY_AUTO_MAX_DAYS else EnergyBucket.MONTH


def period_label(period, bucket):
    """@return The x axis label for a bar: 2026-11-20 (day) or Nov 2026 (month)."""
    return period.isoformat() if bucket == EnergyBucket.DAY else period.strftime("%b %Y")


def energy_kwh(pos, neg, invert=False):
    """@brief Convert stored-sign energy totals into a KWhResult, matching calc_kwh()'s
              handling of an inverted (import is positive) display.
       @param pos Energy from positive readings (>= 0).
       @param neg Energy from negative readings (<= 0).
       @return A KWhResult."""
    if invert:
        return KWhResult(-(pos + neg), -neg, -pos)
    return KWhResult(pos + neg, pos, neg)


def build_energy_bars(records, device, bucket, invert=False):
    """@brief Build the bar chart data for the Energy plot.
       @param records Rows from CT6DataSource.period_energy(): period (date) plus
              CTn_ACT_WATTS_pos / CTn_ACT_WATTS_neg (kWh) for each active CT.
       @param device The DeviceInfo.
       @param bucket EnergyBucket.DAY or EnergyBucket.MONTH.
       @param invert If True show imported energy as positive.
       @return (labels, bars, totals): x axis labels, a list of dicts
               (ct, name, pos: [kWh], neg: [kWh]) and a dict ct -> KWhResult."""
    labels = [period_label(r["period"], bucket) for r in records]
    bars = []
    totals = {}
    for ct_number, name in device.active_cts():
        col = act_watts_field(ct_number)
        pos = [float(r.get(f"{col}_pos") or 0.0) for r in records]
        neg = [float(r.get(f"{col}_neg") or 0.0) for r in records]
        totals[ct_number] = energy_kwh(sum(pos), sum(neg), invert)
        if invert:
            pos, neg = [-n for n in neg], [-p for p in pos]
        bars.append({"ct": ct_number, "name": name,
                     "pos": [round(v, 3) for v in pos], "neg": [round(v, 3) for v in neg]})
    return labels, bars, totals


# ---------------------------------------------------------------- CSV export

_CT_COLUMN = re.compile(r"^CT([1-6])_")


def csv_column_name(column, device):
    """@return The CSV header for a DB column: CT columns get the CT's name added,
               e.g. 'CT1_ACT_WATTS (Grid)'. Other columns are unchanged."""
    m = _CT_COLUMN.match(column)
    if m:
        name = device.ct_names[int(m.group(1)) - 1]
        if name:
            return f"{column} ({name})"
    return column


def rows_to_csv(rows, device):
    """@brief Convert DB rows to CSV text. Every column is included, with values as stored.
       @param rows Row dicts (as returned by CT6DataSource.read_rows()).
       @param device The DeviceInfo (for CT names in the header).
       @return The CSV text."""
    out = io.StringIO()
    if not rows:
        return ""
    columns = list(rows[0].keys())
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow([csv_column_name(c, device) for c in columns])
    for r in rows:
        writer.writerow([r[c].strftime(X_FORMAT) if c == TIMESTAMP and r[c] is not None else r[c]
                         for c in columns])
    return out.getvalue()


def energy_to_csv(records, device, bucket):
    """@brief Convert period_energy() records to CSV text (the Energy view's bar figures).
              Values keep the stored sign: positive readings, negative readings and their net.
       @return The CSV text."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    header = ["PERIOD"]
    cts = device.active_cts()
    for n, name in cts:
        col = act_watts_field(n)
        header += [f"{col}_POS_KWH ({name})", f"{col}_NEG_KWH ({name})", f"{col}_NET_KWH ({name})"]
    writer.writerow(header)
    for r in records:
        row = [r["period"].isoformat() if bucket == EnergyBucket.DAY else r["period"].strftime("%Y-%m")]
        for n, _ in cts:
            col = act_watts_field(n)
            pos = float(r.get(f"{col}_pos") or 0.0)
            neg = float(r.get(f"{col}_neg") or 0.0)
            row += [f"{pos:.4f}", f"{neg:.4f}", f"{pos + neg:.4f}"]
        writer.writerow(row)
    return out.getvalue()


def csv_filename(device_id, start_dt, stop_dt, label):
    """@return e.g. HOUSE_20261120-0000_20261120-2359_Min.csv"""
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", device_id)
    return f"{safe}_{start_dt:%Y%m%d-%H%M}_{stop_dt:%Y%m%d-%H%M}_{label}.csv"


# ---------------------------------------------------------------- live

LIVE_WINDOW = timedelta(minutes=15)
LIVE_OK_SECS = 10
LIVE_STALE_SECS = 60
LIVE_FIELDS = (BaseConstants.VOLTAGE, BaseConstants.FREQUENCY, BaseConstants.TEMPERATURE, BaseConstants.RSSI_DBM)


def live_status(age_secs):
    """@brief Classify how fresh a device's data is.
       @param age_secs Seconds since the newest row, or None if there is no data.
       @return "ok" (< 10 s), "stale" (< 60 s) or "offline"."""
    if age_secs is None or age_secs >= LIVE_STALE_SECS:
        return "offline"
    return "ok" if age_secs < LIVE_OK_SECS else "stale"


def format_duration(secs):
    """@return A short duration, e.g. '45 s', '5 min', '3 h', '2 days'."""
    secs = max(0, int(secs))
    if secs < 60:
        return f"{secs} s"
    if secs < 3600:
        return f"{secs // 60} min"
    if secs < 86400:
        return f"{secs // 3600} h"
    days = secs // 86400
    return f"{days} day{'s' if days != 1 else ''}"


def format_age(age_secs):
    """@return A short 'time since' string, e.g. '3 s ago', '5 min ago', '2 h ago', '4 days ago'."""
    if age_secs is None:
        return "no data"
    age_secs = max(0, int(age_secs))
    if age_secs < 60:
        return f"{age_secs} s ago"
    if age_secs < 3600:
        return f"{age_secs // 60} min ago"
    if age_secs < 86400:
        return f"{age_secs // 3600} h ago"
    days = age_secs // 86400
    return f"{days} day{'s' if days != 1 else ''} ago"


def live_columns(device):
    """@return The DB columns the Live tab needs for a device (keeps worker messages small)."""
    return [TIMESTAMP] + [act_watts_field(n) for n, _ in device.active_cts()] + list(LIVE_FIELDS)


def merge_live_rows(existing, new_rows, now, window=LIVE_WINDOW):
    """@brief Append new rows to a device's rolling Live window and drop rows older than the window.
       @param existing The current list of rows (oldest first).
       @param new_rows Newer rows (oldest first).
       @param now The current datetime.
       @return The new list of rows."""
    cutoff = now - window
    rows = existing + list(new_rows)
    i = 0
    while i < len(rows) and rows[i][TIMESTAMP] < cutoff:
        i += 1
    return rows[i:]


# ---------------------------------------------------------------- kWh

@dataclass
class KWhResult:
    total: float
    positive: float
    negative: float


def calc_kwh(rows, column, invert=False):
    """@brief Calculate kWh from active power readings (as ct6_dash's _calcKWH()).
              Each reading is multiplied by the time since the previous reading.
       @param rows The DB rows (dicts with a TIMESTAMP datetime).
       @param column The xxx_ACT_WATTS column.
       @param invert If True negate the values first.
       @return A KWhResult."""
    total = pos = neg = 0.0
    last_time = None
    for row in rows:
        this_time = row[TIMESTAMP]
        watts = row.get(column)
        if watts is None:
            continue
        if invert:
            watts = -watts
        if last_time is not None:
            wh = (this_time - last_time).total_seconds() / 3600.0 * watts
            if wh >= 0.0:
                pos += wh
            else:
                neg += wh
            total += wh
        last_time = this_time
    return KWhResult(total / 1000.0, pos / 1000.0, neg / 1000.0)


def summary_row(ct_number, sensor_name, kwh, invert=False):
    """@brief Build a kWh summary table row (as ct6_dash's _updateSummaryTable()).
              The positive/negative columns are swapped back when inverted so
              that they always refer to the same direction of power flow.
       @return A dict with ct, sensor, total, positive, negative (strings)."""
    pos, neg = (kwh.negative, kwh.positive) if invert else (kwh.positive, kwh.negative)
    return {"ct": ct_number,
            "sensor": sensor_name,
            "total": _kwh_text(kwh.total),
            "positive": _kwh_text(pos),
            "negative": _kwh_text(neg)}


def _kwh_text(value):
    """@return value to 2 decimal places, without a '-0.00'."""
    return f"{0.0 if abs(value) < 0.005 else value:.2f}"


# ---------------------------------------------------------------- peak day

@dataclass
class PeakDayResult:
    peak_day: object        # date or None
    peak_kwh: float         # None if no complete days
    total_days: int
    incomplete_days: int


def peak_daily_kwh(day_records):
    """@brief Find the day with the largest absolute daily kWh (as ct6_dash's _findPeakDailyKWh()).
              Days without a full set of 24 hourly samples are ignored.
       @param day_records Iterable of dicts with day, avg_w and sample_count keys
              (from the hour resolution table grouped by day).
       @return A PeakDayResult."""
    peak_day = None
    peak_kwh = None
    total = incomplete = 0
    for rec in day_records:
        avg_w = rec.get("avg_w")
        day = rec.get("day")
        count = rec.get("sample_count")
        if avg_w is None or day is None:
            continue
        total += 1
        if count is None or count < HOURS_PER_DAY:
            incomplete += 1
            continue
        daily = float(avg_w) * 24.0 / 1000.0
        if peak_kwh is None or abs(daily) > abs(peak_kwh):
            peak_kwh = daily
            peak_day = day
    return PeakDayResult(peak_day, peak_kwh, total, incomplete)


class PeakWindow(Enum):
    """@brief The part of each day searched by the peak day finder."""
    ALL_DAY = "All day"
    OUTSIDE_OFFPEAK = "Outside off-peak"
    CUSTOM = "From / to"


class PeakEnergy(Enum):
    """@brief The energy used by the peak day finder."""
    NET = "Net"
    IMPORT = "Import"
    EXPORT = "Export"


class PeakUnit(Enum):
    """@brief What the peak day finder looks for."""
    KWH = "kWh"         # The day with the most energy
    KW = "kW"           # The highest power (one minute average)


SLOTS_PER_DAY = 48
SLOT_MINUTES = 30
PEAK_MIN_SLOT_MINUTES = 15      # A half-hour with fewer minutes of data makes its day incomplete


def _slot_index(hhmm, label):
    """@return The number of the half-hour (0-47) starting at HH:MM."""
    try:
        t = datetime.strptime(str(hhmm).strip(), "%H:%M")
    except ValueError:
        raise ValueError(f"The {label} time must be HH:MM.")
    if t.minute % SLOT_MINUTES:
        raise ValueError(f"The {label} time must be on the hour or half hour.")
    return t.hour * 2 + t.minute // SLOT_MINUTES


def window_slots(from_time, to_time):
    """@brief Get the half-hours in a time of day window.
       @param from_time HH:MM, the start of the window.
       @param to_time HH:MM, the end of the window. If this is before from_time the window crosses midnight.
       @return A list of (day_offset, slot_index), where day_offset is 1 for half-hours after midnight
               in a window that crosses it. Equal times (e.g. 00:00 to 00:00) are a full 24 hours.
       @raise ValueError if a time is not valid."""
    first, end = _slot_index(from_time, "From"), _slot_index(to_time, "To")
    if end <= first:
        end += SLOTS_PER_DAY
    return [divmod(i, SLOTS_PER_DAY) for i in range(first, end)]


def window_datetimes(start_day, stop_day, from_time, to_time):
    """@return (start, stop) datetimes covering the window on each day from start_day to stop_day."""
    slots = window_slots(from_time, to_time)

    def dt(day, slot):
        offset, index = slot
        return datetime.combine(day + timedelta(days=offset), datetime.min.time()) \
            + timedelta(minutes=index * SLOT_MINUTES)
    return dt(start_day, slots[0]), dt(stop_day, slots[-1]) + timedelta(minutes=SLOT_MINUTES, seconds=-1)


def peak_window_kwh(slot_records, start_day, stop_day, from_time, to_time, energy, import_negative=True,
                    exclude=()):
    """@brief Find the day with the most energy in a time of day window.
              Each window belongs to the day it starts on. A day with missing data is ignored: every
              half-hour needs at least PEAK_MIN_SLOT_MINUTES minutes, and a few missing minutes are
              filled with the half-hour's average.
       @param slot_records half_hour_energy() dicts.
       @param start_day The first day (date).
       @param stop_day The last day (date).
       @param from_time HH:MM
       @param to_time HH:MM
       @param energy A PeakEnergy. For NET, the largest value in either direction is found.
       @param import_negative True if import power is negative on this CT (CT6 default).
       @param exclude Half-hours (datetimes) to leave out, e.g. cheap EV charging slots.
       @return A PeakDayResult. For NET peak_kwh is positive for import and negative for export."""
    by_slot = {r["slot"]: r for r in slot_records}
    slots = window_slots(from_time, to_time)
    peak_day = peak_kwh = None
    total = incomplete = 0
    day = start_day
    while day <= stop_day:
        midnight = datetime.combine(day, datetime.min.time())
        wanted = [midnight + timedelta(days=offset, minutes=index * SLOT_MINUTES) for offset, index in slots]
        wanted = [s for s in wanted if s not in exclude]
        found = [by_slot[s] for s in wanted if s in by_slot]
        day += timedelta(days=1)
        if not found:
            continue            # No data (as ct6_dash, not counted as an incomplete day)
        total += 1
        if len(found) < len(wanted) or any(r["minutes"] < PEAK_MIN_SLOT_MINUTES for r in found):
            incomplete += 1
            continue
        pos = neg = 0.0
        for r in found:
            # More than 30 minutes is possible when the clocks go back, that is not scaled.
            scale = max(1.0, SLOT_MINUTES / r["minutes"])
            pos += r["pos_kwh"] * scale
            neg -= r["neg_kwh"] * scale
        imported, exported = (neg, pos) if import_negative else (pos, neg)
        kwh = {PeakEnergy.IMPORT: imported, PeakEnergy.EXPORT: exported}.get(energy, imported - exported)
        if peak_kwh is None or abs(kwh) > abs(peak_kwh):
            peak_kwh, peak_day = kwh, midnight.date()
    return PeakDayResult(peak_day, peak_kwh, total, incomplete)


def _import_export_net(w, energy, import_negative):
    """@return The import or export power (never negative), or the net power (positive = import)."""
    net = -w if import_negative else w
    return {PeakEnergy.IMPORT: max(net, 0.0), PeakEnergy.EXPORT: max(-net, 0.0)}.get(energy, net)


def peak_window_power(slot_powers, start_day, stop_day, from_time, to_time, energy, import_negative=True,
                      exclude=()):
    """@brief Find the half-hour holding the highest one minute average power in a time of day window.
       @param slot_powers half_hour_power() dicts.
       The other parameters are as peak_window_kwh().
       @return The start of the half-hour (datetime), or None if there's no data."""
    first, last = window_datetimes(start_day, stop_day, from_time, to_time)
    times = {index for _, index in window_slots(from_time, to_time)}
    best_slot, best = None, -1.0
    for r in slot_powers:
        slot = r["slot"]
        if not first <= slot <= last or slot.hour * 2 + slot.minute // SLOT_MINUTES not in times or slot in exclude:
            continue
        w = max(abs(_import_export_net(float(r[k]), energy, import_negative)) for k in ("min_w", "max_w"))
        if w > best:
            best_slot, best = slot, w
    return best_slot


def peak_minute(rows, column, energy, import_negative=True):
    """@brief Find the minute with the highest power.
       @param rows Minute resolution rows.
       @return (datetime, watts). For NET watts is positive for import and negative for export."""
    powers = [(r[TIMESTAMP], _import_export_net(float(r[column]), energy, import_negative))
              for r in rows if r.get(column) is not None]
    return max(powers, key=lambda p: abs(p[1]))


def peak_power_text(ct_name, start_day, stop_day, from_time, to_time, energy, when, watts, ev_excluded=False):
    """@return The message for the highest power found.
       @param when The time of the peak minute, or None if there's no data.
       @param watts As returned by peak_minute().
       @param ev_excluded True if cheap EV charging half-hours were left out."""
    window = "" if from_time == to_time else f" {from_time}-{to_time}"
    if when is None:
        return f"{ct_name}: No data{f' for{window}' if window else ''} found between {start_day} and {stop_day}."
    if energy != PeakEnergy.NET and watts < 5:
        other = PeakEnergy.EXPORT if energy == PeakEnergy.IMPORT else PeakEnergy.IMPORT
        return f"{ct_name}: No {energy.value.lower()}{window} found between {start_day} and {stop_day}. " \
               f"Try {other.value} if this CT is fitted the other way round."
    kind = energy.value.lower()
    if energy == PeakEnergy.NET:
        kind = "net import" if watts >= 0 else "net export"
    text = f"{ct_name}: Peak {kind}{window} = {abs(watts) / 1000:.2f} kW at {when:%H:%M} on {when.date()} " \
           "(1 minute average)."
    if ev_excluded:
        text += " Cheap EV charging half-hours were left out."
    return text


def peak_window_text(ct_name, start_day, stop_day, from_time, to_time, energy, result, ev_excluded=0):
    """@return The peak day message for a time of day window and/or import or export energy.
       @param ev_excluded The number of cheap EV charging half-hours left out on the peak day."""
    window = "" if from_time == to_time else f" {from_time}-{to_time}"
    if result.peak_day is None:
        return f"{ct_name}: No days with complete data{f' for{window}' if window else ''} found between " \
               f"{start_day} and {stop_day}."
    if energy != PeakEnergy.NET and result.peak_kwh < 0.005:
        other = PeakEnergy.EXPORT if energy == PeakEnergy.IMPORT else PeakEnergy.IMPORT
        return f"{ct_name}: No {energy.value.lower()}{window} found between {start_day} and {stop_day}. " \
               f"Try {other.value} if this CT is fitted the other way round."
    kind = energy.value.lower()
    if energy == PeakEnergy.NET:
        kind = "net import" if result.peak_kwh >= 0 else "net export"
    text = f"{ct_name}: Peak {kind}{window} = {abs(result.peak_kwh):.2f} kWh on {result.peak_day}."
    if ev_excluded:
        text += f" ({ev_excluded} cheap EV charging half-hour{'s' if ev_excluded != 1 else ''} left out that day)"
    if result.incomplete_days > 0:
        text += f" ({result.incomplete_days} of {result.total_days} day(s) ignored due to incomplete data)"
    return text


def peak_result_text(ct_name, start_dt, stop_dt, result):
    """@return The peak day message shown to the user (same text as ct6_dash)."""
    start_s = start_dt.strftime("%Y-%m-%d")
    stop_s = stop_dt.strftime("%Y-%m-%d")
    if result.peak_day is None:
        return f"{ct_name}: No complete days (24 hours of data) found between {start_s} and {stop_s}."
    text = f"{ct_name}: Peak daily kWh = {abs(result.peak_kwh):.2f} kWh on {result.peak_day}."
    if result.incomplete_days > 0:
        text += f" ({result.incomplete_days} of {result.total_days} day(s) ignored due to incomplete data)"
    return text
