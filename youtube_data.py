"""YouTube Data API v3 + YouTube Analytics API v2 calls."""
import pandas as pd
from googleapiclient.discovery import build


def _yt(creds):
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def _yta(creds):
    return build("youtubeAnalytics", "v2", credentials=creds, cache_discovery=False)


def my_channels(creds):
    """Channels the signed-in account authorised (for Brand Accounts: the one picked on the consent screen)."""
    resp = _yt(creds).channels().list(part="snippet,statistics", mine=True, maxResults=50).execute()
    return resp.get("items", [])


def run_report(creds, start, end, metrics, dimensions=None, sort=None, max_results=None, filters=None):
    args = dict(ids="channel==MINE", startDate=start, endDate=end, metrics=metrics)
    if dimensions:
        args["dimensions"] = dimensions
    if sort:
        args["sort"] = sort
    if max_results:
        args["maxResults"] = max_results
    if filters:
        args["filters"] = filters
    resp = _yta(creds).reports().query(**args).execute()
    cols = [h["name"] for h in resp.get("columnHeaders", [])]
    return pd.DataFrame(resp.get("rows", []), columns=cols)


def video_titles(creds, video_ids):
    titles = {}
    ids = list(video_ids)
    for i in range(0, len(ids), 50):
        resp = _yt(creds).videos().list(part="snippet", id=",".join(ids[i:i + 50])).execute()
        for v in resp.get("items", []):
            titles[v["id"]] = v["snippet"]["title"]
    return titles
