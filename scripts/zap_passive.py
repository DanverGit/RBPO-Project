"""Run Cinema Booking smoke traffic through ZAP and save passive DAST evidence."""

import argparse
from functools import partial
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time
from urllib.parse import urlencode, urlsplit

from passive_dast import read_observations, summarize


TARGET = "http://api:8080"
ZAP_IMAGE = "zaproxy/zap-stable:2.17.1"
# ZAP can treat private addresses on its own listening port as its control API.
ZAP_PORT = "8081"
CONTEXT = "CinemaBooking"


def zap_api(container, key, endpoint, *, wait=False, **query):
    # ZAP recognises control calls on its container port. The host port serves the smoke proxy.
    url = f"http://127.0.0.1:{ZAP_PORT}/JSON/{endpoint}/"
    if query:
        url += "?" + urlencode(query)
    command = ["docker", "exec", container, "curl", "--noproxy", "*", "--fail", "--silent", "--show-error",
               "--max-time", "10", "--header", f"X-ZAP-API-Key: {key}"]
    if wait:
        command.extend(["--retry", "25", "--retry-all-errors", "--retry-delay", "2", "--retry-max-time", "75"])
    result = subprocess.run([*command, url], stdout=subprocess.PIPE)
    if result.returncode:
        raise RuntimeError(f"ZAP API {endpoint} failed with exit code {result.returncode}")
    response = json.loads(result.stdout)
    if not isinstance(response, dict) or "code" in response:
        raise RuntimeError(f"ZAP API {endpoint} returned an error")
    return response


def save_json(reports_dir, name, value):
    (reports_dir / name).write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def run_smoke(reports_dir, proxy_url):
    command = [sys.executable, "-u", str(Path(__file__).with_name("smoke.py")),
               "--observations", str(reports_dir / "smoke-http.jsonl")]
    env = {**os.environ, "API": TARGET, "SMOKE_API_PROXY": proxy_url, "PYTHONIOENCODING": "utf-8"}
    with (reports_dir / "smoke.log").open("w", encoding="utf-8") as log:
        with subprocess.Popen(command, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              encoding="utf-8") as smoke:
            for line in smoke.stdout:
                print(line, end="", flush=True)
                log.write(line)
            return smoke.wait()


def collect_reports(api, reports_dir):
    deadline = time.monotonic() + 90
    while int(api("pscan/view/recordsToScan")["recordsToScan"]) != 0:
        if time.monotonic() >= deadline:
            raise RuntimeError("Timed out waiting for the ZAP passive queue")
        time.sleep(2)

    raw_alerts = api("alert/view/alerts", baseurl=TARGET)["alerts"]
    if not isinstance(raw_alerts, list):
        raise RuntimeError("ZAP API returned an invalid alert list")
    alerts = []
    for alert in raw_alerts:
        url = urlsplit(alert["url"])
        if f"{url.scheme}://{url.netloc}" == TARGET:
            alerts.append({"rule": alert["pluginId"], "alert": alert.get("alert"), "risk": alert.get("risk"),
                           "confidence": alert.get("confidence"), "method": alert.get("method"), "path": url.path})
    save_json(reports_dir, "zap-passive.json", {"mode": "passive", "target": TARGET, "alerts": alerts})

    urls = api("core/view/urls", baseurl=TARGET)["urls"]
    if not isinstance(urls, list):
        raise RuntimeError("ZAP API returned an invalid URL list")
    routes = {url.split("?", 1)[0] for url in urls}
    observed = {"observed_url_count": len(urls),
                "viewer_path_observed": f"{TARGET}/bookings/my" in routes,
                "staff_path_observed": f"{TARGET}/staff/bookings" in routes}
    save_json(reports_dir, "zap-observed.json", observed)

    try:
        coverage = summarize(read_observations(reports_dir / "smoke-http.jsonl"))
    except ValueError as error:
        raise RuntimeError(f"Proxy smoke coverage: {error}. See smoke.log.") from None
    save_json(reports_dir, "dast-coverage.json", coverage)
    if not observed["viewer_path_observed"] or not observed["staff_path_observed"]:
        raise RuntimeError("ZAP did not observe both the viewer and staff endpoints")


def run(reports_dir, compose_project):
    reports_dir.mkdir(parents=True, exist_ok=True)
    key = secrets.token_hex(32)
    container = subprocess.check_output([
        "docker", "run", "--detach", "--rm", "--network", f"{compose_project}_default",
        "--publish", f"127.0.0.1::{ZAP_PORT}", "--env", f"ZAP_PORT={ZAP_PORT}", ZAP_IMAGE,
        "zap.sh", "-daemon", "-host", "0.0.0.0", "-port", ZAP_PORT, "-config", f"api.key={key}",
    ], text=True).strip()
    try:
        port = subprocess.check_output(["docker", "port", container, f"{ZAP_PORT}/tcp"], text=True).strip()
        api = partial(zap_api, container, key)
        version = api("core/view/version", wait=True)
        if not isinstance(version.get("version"), str):
            raise RuntimeError("ZAP did not report a version")
        save_json(reports_dir, "zap-version.json", version)
        image_id = subprocess.check_output(["docker", "inspect", "--format", "{{.Image}}", container], text=True)
        (reports_dir / "zap-image-id.txt").write_text(image_id, encoding="utf-8")

        if not api("context/action/newContext", contextName=CONTEXT).get("contextId"):
            raise RuntimeError("ZAP did not create the Cinema Booking context")
        if api("context/action/includeInContext", contextName=CONTEXT, regex=f"{TARGET}/.*").get("Result") != "OK":
            raise RuntimeError("ZAP did not set the Cinema Booking scope")
        if api("pscan/action/setScanOnlyInScope", onlyInScope="true").get("Result") != "OK":
            raise RuntimeError("ZAP did not restrict passive scanning to the configured scope")
        rules = api("pscan/view/scanners")
        if not any(str(rule.get("enabled")).lower() == "true" for rule in rules["scanners"]):
            raise RuntimeError("ZAP has no enabled passive scan rules")
        save_json(reports_dir, "zap-passive-rules.json", rules)

        smoke_status = run_smoke(reports_dir, f"http://{port}")
        collect_reports(api, reports_dir)
        return smoke_status
    finally:
        subprocess.run(["docker", "stop", container], stdout=subprocess.DEVNULL)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports_dir", type=Path, help="directory for ZAP and smoke reports")
    args = parser.parse_args()
    compose_project = os.environ.get("COMPOSE_PROJECT_NAME")
    if not compose_project:
        parser.error("set COMPOSE_PROJECT_NAME to the running Compose project name")
    try:
        return run(args.reports_dir, compose_project)
    except subprocess.CalledProcessError as error:
        # Docker run arguments include the ZAP API key.
        print(f"Docker {error.cmd[1]} failed with exit code {error.returncode}", file=sys.stderr)
    except (OSError, RuntimeError) as error:
        print(error, file=sys.stderr)
    except (KeyError, TypeError, ValueError):
        print("Invalid ZAP response or smoke observations", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
