"""MCP server for reading holidays from an authenticated CSV endpoint."""

import csv  # Parses the API's CSV response into rows.
import logging  # Writes diagnostic messages, such as API connection errors.
import os  # Reads configuration values from environment variables and the .env file.
import re  # Splits date ranges and validates date strings.
from dataclasses import asdict, dataclass  # Defines the Holiday data structure and converts it to a dictionary.
from datetime import date  # Parses dates and checks whether holidays overlap a month.
from io import StringIO  # Lets csv.DictReader read CSV text as a file-like stream.
from typing import Any  # Allows flexible type annotations for structured tool results.

import requests  # Sends HTTP requests to the external holiday API.
from dotenv import load_dotenv  # Loads configuration values from the .env file.
from mcp.server.fastmcp import FastMCP  # Creates the MCP server and registers tools, resources, and prompts.
from mcp.server.fastmcp.prompts import base  # Builds MCP prompt messages.
from pydantic import Field  # Adds descriptions and validation constraints to MCP input parameters.
from requests.auth import HTTPBasicAuth  # Adds Basic Authentication using a username and password.


load_dotenv()
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper())
logger = logging.getLogger("holiday_mcp")
mcp = FastMCP("HolidayMCP", log_level="ERROR")

class HolidayAPIError(RuntimeError):
    """Safe, user-facing error raised for upstream API and CSV failures."""

@dataclass(frozen=True)
class Holiday:
    name: str
    date: str
    day: str
    start_date: str | None
    end_date: str | None


def _required_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise HolidayAPIError(
            f"Server configuration is missing {name}. Set it in the .env file."
        )
    return value


def _fetch_csv() -> str:
    """Fetch the CSV using Basic Auth; never include credentials in errors/logs."""
    url = _required_env("HOLIDAY_API_URL")
    basic_token = os.getenv("HOLIDAY_API_BASIC_TOKEN", "").strip()
    if basic_token:
        auth: HTTPBasicAuth | None = None
    else:
        username = _required_env("HOLIDAY_API_USERNAME")
        password = _required_env("HOLIDAY_API_PASSWORD")
        auth = HTTPBasicAuth(username, password)
    try:
        timeout = float(os.getenv("HOLIDAY_API_TIMEOUT_SECONDS", "20"))
        if timeout <= 0:
            raise ValueError
    except ValueError as exc:
        raise HolidayAPIError(
            "HOLIDAY_API_TIMEOUT_SECONDS must be a positive number."
        ) from exc

    try:
        with requests.Session() as session:
            headers = {"Accept": "text/csv, text/plain;q=0.9, */*;q=0.8"}
            if basic_token:
                headers["Authorization"] = f"Basic {basic_token}"
            response = session.get(
                url,
                auth=auth,
                headers=headers,
                timeout=timeout,
            )
            response.raise_for_status()
    except requests.exceptions.Timeout as exc:
        logger.warning("Holiday API request timed out")
        raise HolidayAPIError("The holiday service timed out. Please try again.") from exc
    except requests.exceptions.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else "unknown"
        logger.warning("Holiday API returned HTTP %s", status)
        if status in (401, 403):
            raise HolidayAPIError(
                "The holiday service rejected authentication. Check the configured credentials."
            ) from exc
        raise HolidayAPIError(
            f"The holiday service returned HTTP {status}. Please try again later."
        ) from exc
    except requests.exceptions.RequestException as exc:
        logger.warning("Holiday API connection failed: %s", type(exc).__name__)
        raise HolidayAPIError(
            "Could not connect to the holiday service. Check the URL and network connection."
        ) from exc

    # The feed is UTF-8 but its Content-Type has no charset, so requests would
    # fall back to ISO-8859-1 and garble characters such as "\u2019". Decode the raw
    # bytes as UTF-8 (dropping any BOM), and only fall back if that fails.
    try:
        text = response.content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = response.text.lstrip("\ufeff")

    if not text.strip():
        raise HolidayAPIError("The holiday service returned an empty CSV response.")
    return text

def _parse_iso_date(value: str) -> date:
    """Parse YYYY-MM-DD, allowing zero-padded or unpadded month/day values."""
    match = re.fullmatch(r"\s*(\d{4})-(\d{1,2})-(\d{1,2})\s*", value)
    if not match:
        raise ValueError(f"Unsupported date: {value!r}")
    return date(*(int(part) for part in match.groups()))


def _parse_holiday_csv(csv_text: str) -> list[Holiday]:
    try:
        reader = csv.DictReader(StringIO(csv_text, newline=""))
        if not reader.fieldnames:
            raise HolidayAPIError("The holiday service returned a CSV without headers.")
        columns = {column.strip().casefold(): column for column in reader.fieldnames if column}
        required = {"holiday", "date", "day"}
        missing = required - columns.keys()
        if missing:
            raise HolidayAPIError(
                "The holiday CSV is missing required column(s): " + ", ".join(sorted(missing))
            )

        holidays: list[Holiday] = []
        for line_number, row in enumerate(reader, start=2):
            if None in row and row[None]:
                raise HolidayAPIError(
                    f"Invalid holiday CSV data on row {line_number}: too many columns."
                )
            if not row or not any((value or "").strip() for value in row.values()):
                continue
            try:
                name = (row[columns["holiday"]] or "").strip()
                date_text = (row[columns["date"]] or "").strip()
                day_text = (row[columns["day"]] or "").strip()
                if not name or not date_text:
                    raise ValueError("holiday name and date are required")
                start, end = _date_range(date_text)
                holidays.append(
                    Holiday(
                        name=name,
                        date=date_text,
                        day=day_text,
                        start_date=start.isoformat() if start else None,
                        end_date=end.isoformat() if end else None,
                    )
                )
            except (KeyError, ValueError) as exc:
                raise HolidayAPIError(
                    f"Invalid holiday CSV data on row {line_number}: {exc}"
                ) from exc
        return holidays
    except csv.Error as exc:
        raise HolidayAPIError("The holiday service returned malformed CSV data.") from exc


def _date_range(value: str) -> tuple[date | None, date | None]:
    """Parse a single date or a range such as '2026-05-26 to 2026-05-31'."""
    parts = re.split(r"\s+to\s+", value, maxsplit=1, flags=re.IGNORECASE)
    start = _parse_iso_date(parts[0])
    end = _parse_iso_date(parts[1]) if len(parts) == 2 else start
    if end < start:
        raise ValueError("end date is earlier than start date")
    return start, end


def _holiday_overlaps_month(holiday: Holiday, year: int, month: int) -> bool:
    start = _parse_iso_date(holiday.start_date or holiday.date.split(" to ", 1)[0])
    end = _parse_iso_date(holiday.end_date or holiday.date.split(" to ")[-1])
    month_start = date(year, month, 1)
    month_end = date(year + (month == 12), month % 12 + 1, 1)
    return start < month_end and end >= month_start

@mcp.tool(
    name="get_holidays_by_month",
    description="Return holiday details for a calendar month as structured JSON.",
)
def get_holidays_by_month(
    year: int = Field(description="Four-digit year, for example 2026", ge=1, le=9998),
    month: int = Field(description="Calendar month, from 1 (January) through 12 (December)", ge=1, le=12),
) -> dict[str, Any]:
    """Return holidays whose date or date range overlaps the requested month."""
    holidays = _parse_holiday_csv(_fetch_csv())
    matches = [h for h in holidays if _holiday_overlaps_month(h, year, month)]
    return {"year": year, "month": month, "count": len(matches), "holidays": [asdict(h) for h in matches]}


@mcp.tool(name="get_holidays_csv", description="Return this year's complete holiday list as CSV.")
def get_holidays_csv() -> str:
    return _fetch_csv()


@mcp.resource("holidays://csv", mime_type="text/csv")
def holidays_csv_resource() -> str:
    """Expose the current complete holiday CSV as a read-only resource."""
    return _fetch_csv()


@mcp.resource("holidays://{year}/{month}", mime_type="application/json")
def holidays_month_resource(year: int, month: int) -> dict[str, Any]:
    """Expose month-filtered holiday data as a URI-addressable resource."""
    return get_holidays_by_month(year, month)


@mcp.prompt(name="holidays_for_month", description="Find and summarize holidays in a month.")
def holidays_for_month(
    year: str = Field(description="Four-digit year, for example 2026"),
    month: str = Field(description="Month number from 1 to 12"),
) -> list[base.Message]:
    """Create a reusable request to look up and summarize one month's holidays."""
    return [
        base.UserMessage(
            f"Use the get_holidays_by_month tool for year {year} and month {month}. "
            "Summarize the returned holidays in a concise table with holiday name, date range, and day(s). "
            "Preserve the dates exactly as returned, and say when there are no holidays."
        )
    ]


@mcp.prompt(name="annual_holiday_list", description="Retrieve and present the full annual holiday CSV.")
def annual_holiday_list() -> list[base.Message]:
    """Create a reusable request to retrieve and present the full CSV list."""
    return [
        base.UserMessage(
            "Use the get_holidays_csv tool to retrieve the complete holiday list. "
            "Present the CSV rows in a readable table while preserving the source values."
        )
    ]


if __name__ == "__main__":
    # stdio is suitable for local MCP hosts; do not print to stdout outside MCP.
    mcp.run(transport="stdio")