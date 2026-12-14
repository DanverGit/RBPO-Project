"""Summarize redacted smoke responses for passive DAST coverage evidence."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path


ROUTE_SCOPE = {
    ("GET", "/health"): "anonymous",
    ("GET", "/movies"): "anonymous",
    ("GET", "/sessions"): "anonymous",
    ("GET", "/sessions/{id}/seats"): "anonymous",
    ("POST", "/bookings"): "viewer",
    ("GET", "/bookings/my"): "viewer",
    ("GET", "/bookings/{id}"): "viewer",
    ("DELETE", "/bookings/{id}"): "viewer",
    ("GET", "/staff/bookings"): "staff",
    ("DELETE", "/staff/bookings/{id}"): "staff",
    ("POST", "/staff/sessions"): "staff",
    ("PATCH", "/staff/sessions/{id}"): "staff",
    ("PATCH", "/staff/sessions/{id}/seats/{seatId}"): "staff",
}
OBSERVATION_ROLES = {"anonymous", "viewer", "staff", "invalid-audience"}
ACCESS_CHECKS = (
    ("anonymous", "GET", "/health", 200),
    ("anonymous", "GET", "/bookings/my", 401),
    ("viewer", "GET", "/bookings/my", 200),
    ("invalid-audience", "GET", "/bookings/my", 401),
    ("anonymous", "GET", "/staff/bookings", 401),
    ("viewer", "GET", "/staff/bookings", 403),
    ("staff", "GET", "/staff/bookings", 200),
)


def read_observations(path):
    with path.open(encoding="utf-8") as source:
        for line_number, line in enumerate(source, start=1):
            try:
                observation = json.loads(line)
                if not isinstance(observation, dict) or set(observation) != {
                    "role", "method", "route", "status"
                }:
                    raise ValueError("unexpected observation fields")
                role = observation["role"]
                method = observation["method"]
                route = observation["route"]
                status = observation["status"]
                if role not in OBSERVATION_ROLES or (method, route) not in ROUTE_SCOPE:
                    raise ValueError("unknown role, method or route")
                if type(status) is not int or not 100 <= status <= 599:
                    raise ValueError("expected an HTTP status code")
            except (TypeError, ValueError) as error:
                raise ValueError(f"Observation line {line_number} is invalid: {error}") from None

            yield role, method, route, status


def summarize(observations):
    statuses_by_route = defaultdict(Counter)
    for role, method, route, status in observations:
        statuses_by_route[role, method, route][status] += 1

    if not statuses_by_route:
        raise ValueError("No smoke responses were observed")

    coverage = [
        {"role": role, "method": method, "route": route, "status_counts": dict(sorted(counts.items()))}
        for (role, method, route), counts in sorted(statuses_by_route.items())
    ]
    gaps = [
        {"role": role, "method": method, "route": route}
        for (method, route), role in ROUTE_SCOPE.items()
        if not any(200 <= status < 300 for status in statuses_by_route.get((role, method, route), ()))
    ]
    access_checks = []
    for role, method, route, expected_status in ACCESS_CHECKS:
        observed_statuses = sorted(statuses_by_route.get((role, method, route), ()))
        access_checks.append({
            "role": role,
            "method": method,
            "route": route,
            "expected_status": expected_status,
            "observed_statuses": observed_statuses,
            "confirmed": observed_statuses == [expected_status],
        })

    return {
        "schema_version": 1,
        "source": "redacted smoke HTTP response metadata",
        "mode": "passive coverage summary",
        "coverage": coverage,
        "routes_without_successful_response_for_expected_role": gaps,
        "access_checks": access_checks,
        "limitations": [
            "Coverage represents recorded requests on fixed routes and roles.",
            "ZAP alerts are in the separate passive scan report.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Redacted smoke observations in JSON Lines format")
    parser.add_argument("--output", type=Path, required=True, help="Destination JSON report")
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
        parser.error("The report and the input must have different paths")

    try:
        report = summarize(read_observations(args.input))
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
