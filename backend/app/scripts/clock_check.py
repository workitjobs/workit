"""
How far the API's clock is from this computer's, read from `/health`'s
`server_time` (KAN-1027).

Token checks compare a token's `iat` with the API container's clock and allow
`security.CLOCK_LEEWAY_S` of difference. Supabase stamps `iat` with its own
clock, so a container behind it by more than that refuses every new sign-in.
This asks `/health` several times and prints each answer's offset: the
server's time minus the midpoint of the request on this computer's clock,
so the network's delay mostly cancels out. A negative offset means the
server is behind. Production runs two containers and the Worker picks one per
request at random, so several samples usually reach both.

This computer's clock is the reference: keep it synced (macOS and Windows do
by default). Reads only; writes nothing.

    uv run python -m app.scripts.clock_check                      # production
    uv run python -m app.scripts.clock_check --url http://localhost:8000/health
"""

import argparse
import json
import statistics
import sys
import time
import urllib.request

from app.security import CLOCK_LEEWAY_S

PRODUCTION = "https://api.workitjobs.ai/health"


def sample(url: str) -> tuple[float, float]:
    """One request: (offset in seconds, round trip in seconds)."""
    request = urllib.request.Request(url, headers={"User-Agent": "workit-clock-check"})
    sent = time.time()
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            body = json.load(response)
    except (OSError, ValueError) as exc:
        raise SystemExit(f"Couldn't read {url}: {exc}") from exc
    received = time.time()
    server = body.get("server_time")
    if not isinstance(server, (int, float)):
        raise SystemExit(f"{url} sent no server_time: this API is older than the clock check.")
    return float(server) - (sent + received) / 2, received - sent


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--url", default=PRODUCTION, help=f"health address (default {PRODUCTION})")
    parser.add_argument("--samples", type=int, default=10)
    args = parser.parse_args()

    offsets = []
    for n in range(args.samples):
        offset, trip = sample(args.url)
        offsets.append(offset)
        print(f"{n + 1:>3}  offset {offset:+8.3f} s   round trip {trip * 1000:6.0f} ms")
        time.sleep(0.3)

    # Only a clock behind refuses a new token (its iat looks ahead); one ahead
    # passes it, so the most negative offset is the one that matters.
    behind = min(offsets)
    print(
        f"\nmedian {statistics.median(offsets):+.3f} s, "
        f"range {behind:+.3f} to {max(offsets):+.3f} s, "
        f"allowance {CLOCK_LEEWAY_S} s"
    )
    if behind < -CLOCK_LEEWAY_S:
        print("A container is behind by more than the allowance: new sign-ins fail.")
        sys.exit(1)
    if behind < -0.5:
        print("A container is behind: inside the allowance, so sign-ins still pass.")
    else:
        print("No container is more than half a second behind.")


if __name__ == "__main__":
    main()
