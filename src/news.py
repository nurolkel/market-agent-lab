import yfinance as yf
from pprint import pprint
from html import unescape
import pandas as pd
import json
import re



ticker = yf.Ticker("SPCX")

def clean_html(value:str | None) -> str:
    if not value:
        return ""

    text = re.sub(r"<[^>]+>", "", value)
    return unescape(text).strip()

def clean_news_output(item: dict, ticker: str) -> dict:
    content = item.get("content", {})

    return {
        "ticker": ticker,
        "title": content.get("title", ""),
        "description": content.get("description", ""),
        "summary": content.get("summary", "") or clean_html(content.get("content", "")),
    }

result = clean_news_output(ticker.news[0], "SPCX")

pprint(result)
