"""
data_loader.py
Load the UCI Online Retail II transactions and clean them into product sales
and returns that can be tied to a customer.

The data [README S1]: every invoice line of a UK-based online retailer of
gift-ware between 1 Dec 2009 and 9 Dec 2011, 1,067,371 lines. Many of its
customers are wholesalers. License CC BY 4.0.

Why a parquet copy is kept in data/: the original is a 45 MB Excel file with
two sheets that takes about 4.5 minutes to read. data/online_retail_II_raw.parquet
is the same 1,067,371 lines, unchanged, in a 7 MB file. If it is missing,
`load_raw()` downloads the Excel file from UCI and rebuilds it.

Why each cleaning step exists (the counts are logged by `clean()`):
  - exact duplicate lines    : the two Excel sheets overlap in early December
                               2010, and some lines are double-scanned
  - no Customer ID           : about 23% of lines cannot be tied to a customer,
                               so they cannot count towards anyone's history
  - not a product            : postage, manual adjustments, discounts, bank
                               charges, Amazon fees, gift vouchers and test
                               items have stock codes that are not 5 digits
  - price of zero or less    : free samples and bad-debt adjustments
Cancellations (invoice numbers starting with "C" [S1]) are kept, flagged as
returns, so a customer's spend can be counted net of what they sent back.
"""

import io
import logging
import os
import zipfile

import pandas as pd
import requests

logger = logging.getLogger(__name__)

UCI_ZIP = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"
RAW_FILE = "online_retail_II_raw.parquet"


def load_raw(data_dir):
    """All 1,067,371 invoice lines as published, columns without spaces."""
    path = os.path.join(data_dir, RAW_FILE)
    if not os.path.exists(path):
        logger.info("Downloading Online Retail II from UCI (45 MB) and converting; this takes about 5 minutes")
        r = requests.get(UCI_ZIP, timeout=300)
        r.raise_for_status()
        with zipfile.ZipFile(io.BytesIO(r.content)) as z:
            xlsx = z.read([n for n in z.namelist() if n.endswith(".xlsx")][0])
        sheets = pd.read_excel(io.BytesIO(xlsx), sheet_name=None,
                               dtype={"Invoice": str, "StockCode": str, "Description": str})
        os.makedirs(data_dir, exist_ok=True)
        pd.concat(sheets.values(), ignore_index=True).to_parquet(path, index=False)
    raw = pd.read_parquet(path)
    raw.columns = [c.replace(" ", "") for c in raw.columns]
    return raw


def clean(raw):
    """Product lines tied to a customer. Returns (lines, log) where log counts the lines each step removed."""
    log = [("Invoice lines published", len(raw))]
    df = raw.drop_duplicates()
    log.append(("Exact duplicate lines removed", len(raw) - len(df)))
    n = len(df)
    df = df[df["CustomerID"].notna()]
    log.append(("Lines without a Customer ID removed", n - len(df)))
    n = len(df)
    df = df[df["StockCode"].str.match(r"^\d{5}")]
    log.append(("Non-product lines removed (postage, fees)", n - len(df)))
    n = len(df)
    df = df[df["Price"] > 0]
    log.append(("Lines with a price of zero or less removed", n - len(df)))
    df = df.assign(CustomerID=df["CustomerID"].astype(int),
                   is_return=df["Invoice"].str.startswith("C"),
                   value=df["Quantity"] * df["Price"])
    log.append(("Lines kept", len(df)))
    log.append(("  of which returns (cancelled invoices)", int(df["is_return"].sum())))
    log.append(("Customers", df["CustomerID"].nunique()))
    return df.reset_index(drop=True), pd.DataFrame(log, columns=["step", "lines"])


def load_transactions(data_dir):
    raw = load_raw(data_dir)
    return clean(raw)
