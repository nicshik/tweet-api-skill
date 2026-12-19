#!/usr/bin/env python3
"""Fetch tweet or X Article data from twitterapi.io."""

from __future__ import annotations

import argparse
import json
import sys

from twitterapi_client import blipbird_lookup, extract_tweet_id, get_api_key, request_json


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Fetch X tweet details or X Article data via twitterapi.io."
    )
    parser.add_argument(
        "--provider", choices=("twitterapi", "blipbird"), default="twitterapi",
        help="Blipbird uses only BLIPBIRD_API_KEY and bills successful reads.",
    )
    parser.add_argument("--input", required=True, help="Tweet URL or raw tweet id.")
    parser.add_argument(
        "--mode",
        choices=("auto", "article", "tweet"),
        default="auto",
        help="Lookup mode. Default: auto.",
    )
    parser.add_argument(
        "--api-key",
        help="Optional override. Prefer TWITTERAPI_IO_KEY env var.",
    )
    return parser.parse_args()


def fetch_article(tweet_id: str, api_key: str) -> dict:
    payload = request_json(
        method="GET",
        path="/twitter/article",
        query={"tweet_id": tweet_id},
        api_key=api_key,
    )
    article = payload.get("article")
    if payload.get("status") == "success" and article:
        return {
            "kind": "article",
            "tweet_id": tweet_id,
            "article": article,
            "source": "twitterapi.io",
        }
    raise RuntimeError(payload.get("message") or "Article not found")


def fetch_tweet(tweet_id: str, api_key: str) -> dict:
    payload = request_json(
        method="GET",
        path="/twitter/tweets",
        query={"tweet_ids": tweet_id},
        api_key=api_key,
    )
    tweets = payload.get("tweets") or []
    if payload.get("status") == "success" and tweets:
        return {
            "kind": "tweet",
            "tweet_id": tweet_id,
            "tweet": tweets[0],
            "source": "twitterapi.io",
        }
    raise RuntimeError(payload.get("message") or "Tweet not found")


def fetch_blipbird(tweet_id: str, mode: str) -> dict:
    if mode != "tweet":
        payload = blipbird_lookup(tweet_id, article=True)
        if payload.get("status") == "success" and payload.get("article"):
            return {"kind": "article", "tweet_id": tweet_id,
                    "article": payload["article"], "source": "blipbird"}
        # A failed or unauthorized request should never trigger a second paid read.
        if mode == "article" or payload.get("message") != "article not found":
            raise RuntimeError(payload.get("message") or "Article lookup failed")

    payload = blipbird_lookup(tweet_id, article=False)
    tweets = payload.get("tweets") or []
    if payload.get("status") != "success" or not tweets:
        raise RuntimeError(payload.get("message") or "Tweet not found")
    return {"kind": "tweet", "tweet_id": tweet_id, "tweet": tweets[0], "source": "blipbird"}


def main() -> int:
    args = parse_args()
    try:
        tweet_id = extract_tweet_id(args.input)
        if args.provider == "blipbird":
            if args.api_key is not None:
                raise ValueError("Use BLIPBIRD_API_KEY instead of --api-key for Blipbird.")
            result = fetch_blipbird(tweet_id, args.mode)
        else:
            api_key = get_api_key(args.api_key)

            if args.mode == "article":
                result = fetch_article(tweet_id, api_key)
            elif args.mode == "tweet":
                result = fetch_tweet(tweet_id, api_key)
            else:
                try:
                    result = fetch_article(tweet_id, api_key)
                except RuntimeError:
                    result = fetch_tweet(tweet_id, api_key)

        json.dump(result, sys.stdout, ensure_ascii=False, indent=2)
        sys.stdout.write("\n")
        return 0
    except Exception as exc:  # noqa: BLE001
        sys.stderr.write(f"twitterapi-x-reader error: {exc}\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
