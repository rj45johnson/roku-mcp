#!/usr/bin/env python3
"""roku.py — control a Roku device over the LAN via its ECP API (port 8060).

Stdlib only. Works as a CLI and is imported by roku_mcp.py.

Examples:
  python roku.py discover
  python roku.py info
  python roku.py home
  python roku.py key Down Down Select
  python roku.py launch netflix
  python roku.py search "The Bear"
  python roku.py apps

Set the target once via env var to skip --ip:
  setx ROKU_IP 192.168.219.14   (Windows, new shells)
"""

import os
import sys
import socket
import re
import time
import argparse
from urllib.request import urlopen, Request
from urllib.parse import quote
from urllib.error import HTTPError, URLError

ECP_PORT = 8060
DEFAULT_IP = os.environ.get("ROKU_IP", "192.168.219.14")
SSDP_ADDR, SSDP_PORT = "239.255.255.250", 1900


# ---------- transport ----------
def _post(ip, path):
    url = f"http://{ip}:{ECP_PORT}/{path}"
    try:
        with urlopen(Request(url, method="POST"), timeout=4) as r:
            return True, r.status
    except HTTPError as e:
        if e.code == 403:
            return False, "403 Forbidden — Roku 'Control by mobile apps' is set to Limited. Set it to Default."
        return False, f"HTTP {e.code}"
    except (URLError, socket.timeout, OSError) as e:
        return False, str(e)


def _get(ip, path):
    url = f"http://{ip}:{ECP_PORT}/{path}"
    try:
        with urlopen(url, timeout=4) as r:
            return r.read().decode(errors="ignore")
    except HTTPError as e:
        if e.code == 403:
            raise SystemExit("403 — Limited mode. Set Control by mobile apps → Network access → Default.")
        raise SystemExit(f"HTTP {e.code} from {url}")
    except (URLError, socket.timeout, OSError) as e:
        raise SystemExit(f"Cannot reach Roku at {ip}: {e}")


def _tag(xml, name):
    m = re.search(rf"<{name}>(.*?)</{name}>", xml, re.DOTALL)
    return m.group(1).strip() if m else None


# ---------- discovery ----------
def discover(timeout=4):
    """Return list of (ip, name, model) for Rokus found via SSDP, with subnet fallback."""
    msg = (
        "M-SEARCH * HTTP/1.1\r\n"
        f"HOST: {SSDP_ADDR}:{SSDP_PORT}\r\n"
        'MAN: "ssdp:discover"\r\nST: roku:ecp\r\nMX: 3\r\n\r\n'
    ).encode()
    ips = set()
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
        s.settimeout(timeout)
        s.sendto(msg, (SSDP_ADDR, SSDP_PORT))
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            try:
                data, addr = s.recvfrom(2048)
            except socket.timeout:
                break
            if b"roku" in data.lower():
                ips.add(addr[0])
        s.close()
    except OSError:
        pass

    if not ips:  # fallback: probe :8060 on local /24
        local = _local_ip()
        if local:
            base = local.rsplit(".", 1)[0] + "."
            for i in range(1, 255):
                cand = f"{base}{i}"
                try:
                    with socket.create_connection((cand, ECP_PORT), 0.25):
                        ips.add(cand)
                except OSError:
                    pass

    out = []
    for ip in sorted(ips):
        try:
            xml = _get(ip, "query/device-info")
            out.append((ip, _tag(xml, "user-device-name") or "?", _tag(xml, "model-name") or "?"))
        except SystemExit:
            out.append((ip, "?", "?"))
    return out


def _local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return None


# ---------- high-level actions ----------
APP_ALIASES = {
    "netflix": "Netflix", "youtube": "YouTube", "youtubetv": "YouTube TV",
    "disney": "Disney Plus", "disney+": "Disney Plus", "hulu": "Hulu",
    "prime": "Prime Video", "primevideo": "Prime Video", "amazon": "Prime Video",
    "max": "Max", "hbomax": "Max", "appletv": "Apple TV", "apple": "Apple TV",
    "spotify": "Spotify", "plex": "Plex", "paramount": "Paramount Plus",
    "peacock": "Peacock TV", "tubi": "Tubi", "pluto": "Pluto TV",
}


def list_apps(ip):
    xml = _get(ip, "query/apps")
    return [(m.group(1), m.group(2)) for m in re.finditer(r'<app id="(\d+)"[^>]*>(.*?)</app>', xml)]


def find_app_id(ip, name):
    want = APP_ALIASES.get(name.lower().replace(" ", ""), name).lower()
    for aid, label in list_apps(ip):
        if want in label.lower():
            return aid, label
    return None, None


def send_keys(ip, keys):
    results = []
    for k in keys:
        ok, detail = _post(ip, f"keypress/{quote(k)}")
        results.append((k, ok, detail))
        time.sleep(0.25)
    return results


def type_text(ip, text):
    res = []
    for ch in text:
        ok, detail = _post(ip, f"keypress/Lit_{quote(ch)}")
        res.append((ch, ok, detail))
        time.sleep(0.08)
    return res


# ---------- CLI ----------
def main(argv=None):
    p = argparse.ArgumentParser(description="Control a Roku over the LAN (ECP).")
    p.add_argument("--ip", default=DEFAULT_IP, help=f"Roku IP (default {DEFAULT_IP} or $ROKU_IP)")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("discover")
    sub.add_parser("info")
    sub.add_parser("apps")
    sub.add_parser("home")
    sub.add_parser("on")
    sub.add_parser("off")
    k = sub.add_parser("key"); k.add_argument("keys", nargs="+")
    l = sub.add_parser("launch"); l.add_argument("app")
    s = sub.add_parser("search"); s.add_argument("text"); s.add_argument("--no-go", action="store_true")
    t = sub.add_parser("type"); t.add_argument("text")

    a = p.parse_args(argv)
    ip = a.ip

    if a.cmd == "discover":
        found = discover()
        if not found:
            print("No Roku found. Ensure it's powered on and on this Wi-Fi.")
        for fip, name, model in found:
            print(f"  {fip:15}  {name}  ({model})")
        return

    if a.cmd == "info":
        xml = _get(ip, "query/device-info")
        for t_ in ("user-device-name", "model-name", "power-mode", "network-name",
                   "user-device-location", "serial-number", "software-version"):
            v = _tag(xml, t_)
            if v:
                print(f"  {t_:22} {v}")
        return

    if a.cmd == "apps":
        for aid, label in list_apps(ip):
            print(f"  {aid:12} {label}")
        return

    if a.cmd == "home":
        _report(send_keys(ip, ["Home"])); return
    if a.cmd == "on":
        _report(send_keys(ip, ["PowerOn"])); return
    if a.cmd == "off":
        _report(send_keys(ip, ["PowerOff"])); return
    if a.cmd == "key":
        _report(send_keys(ip, a.keys)); return

    if a.cmd == "launch":
        aid, label = find_app_id(ip, a.app)
        if not aid:
            print(f"App '{a.app}' not installed. Use 'apps' to list."); return
        ok, detail = _post(ip, f"launch/{aid}")
        print(f"  launch {label} ({aid}) -> {'OK' if ok else detail}")
        return

    if a.cmd == "search":
        # open global search, type, optionally select first result
        send_keys(ip, ["Home"])
        time.sleep(1)
        _report(type_text(ip, a.text))
        if not a.no_go:
            time.sleep(0.5)
            send_keys(ip, ["Select"])
        return

    if a.cmd == "type":
        _report(type_text(ip, a.text)); return


def _report(results):
    blocked = [r for r in results if not r[1]]
    if blocked:
        print(f"  Blocked: {blocked[0][2]}")
    else:
        print(f"  Sent: {' '.join(str(r[0]) for r in results)}  -> OK")


if __name__ == "__main__":
    main()
