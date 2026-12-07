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