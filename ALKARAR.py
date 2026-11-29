#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════════════════════════════════════╗
║  ALKARAR ONAI v6.0 — Cyberspace OSINT Framework                     ║
║  Complete Edition with Premium Cyberpunk GUI                            ║
║  ⚠️  For Authorized Security Testing & Educational Purposes ONLY        ║
╚══════════════════════════════════════════════════════════════════════════╝
"""

import os, re, sys, json, time, ssl, socket, sqlite3, threading
import subprocess, webbrowser, queue, traceback
from datetime import datetime
from urllib.parse import quote
from concurrent.futures import ThreadPoolExecutor, as_completed

# ══════════════════════════════════════════════════════════════════════
# OPTIONAL IMPORTS
# ══════════════════════════════════════════════════════════════════════
try:
    import requests
    REQUESTS_OK = True
except ImportError:
    REQUESTS_OK = False

try:
    import nmap
    NMAP_OK = True
except ImportError:
    NMAP_OK = False

try:
    import dns.resolver, dns.zone, dns.query
    DNS_OK = True
except ImportError:
    DNS_OK = False

try:
    import whois as whois_lib
    WHOIS_OK = True
except ImportError:
    WHOIS_OK = False

try:
    from bs4 import BeautifulSoup
    BS4_OK = True
except ImportError:
    BS4_OK = False

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog, font as tkfont

# ══════════════════════════════════════════════════════════════════════
# CONFIGURATION
# ══════════════════════════════════════════════════════════════════════
LOG_DIR    = "logs"
REPORT_DIR = "reports"
os.makedirs(LOG_DIR, exist_ok=True)
os.makedirs(REPORT_DIR, exist_ok=True)

NVD_API_KEY     = os.environ.get("NVD_API_KEY", "")
SHODAN_API_KEY  = os.environ.get("SHODAN_API_KEY", "")
GITHUB_TOKEN    = os.environ.get("GITHUB_TOKEN", "")
VULNERS_API_KEY = os.environ.get("VULNERS_API_KEY", "")

OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")
AI_MODEL    = os.environ.get("AI_MODEL", "qwen3")

# ══════════════════════════════════════════════════════════════════════
# CYBERPUNK PALETTE
# ══════════════════════════════════════════════════════════════════════
class Cyber:
    VOID         = "#000308"
    DEEP_SPACE   = "#05070f"
    NEBULA       = "#0a0e1a"
    DARK_MATTER  = "#0f1420"
    PANEL        = "#0d1220"
    BORDER       = "#1a2540"

    NEON_CYAN    = "#00f0ff"
    CYAN_GLOW    = "#00d4ff"
    CYAN_DIM     = "#0088aa"
    NEON_MAGENTA = "#ff00aa"
    MAGENTA_GLOW = "#ff0080"
    MATRIX_GREEN = "#00ff41"
    GREEN_DIM    = "#00aa2a"
    AMBER        = "#ffb000"
    DANGER       = "#ff2244"
    PLASMA       = "#aa00ff"

    TEXT         = "#c8f0ff"
    TEXT_DIM     = "#607890"
    WHITE        = "#ffffff"

# ══════════════════════════════════════════════════════════════════════
# GLOBAL LOGGER (thread-safe)
# ══════════════════════════════════════════════════════════════════════
class LogBus:
    def __init__(self):
        self.listeners = []
    def subscribe(self, fn):
        self.listeners.append(fn)
    def emit(self, msg, level="INFO"):
        ts = datetime.now().strftime("%H:%M:%S")
        for fn in self.listeners:
            try: fn(ts, level, msg)
            except: pass

LOG = LogBus()

def log(msg, level="INFO"):
    LOG.emit(msg, level)

# ══════════════════════════════════════════════════════════════════════
# MODULE 1 : OSINT ENGINE
# ══════════════════════════════════════════════════════════════════════
class AdvancedOSINT:
    SUBDOMAIN_WORDLIST = [
        "www","mail","ftp","webmail","smtp","ns1","cpanel","whm","api",
        "dev","staging","test","admin","portal","vpn","blog","shop","cdn",
        "app","beta","demo","docs","support","secure","login","sso","auth",
        "dashboard","db","mysql","redis","git","gitlab","jenkins","ci","cdn",
    ]

    def __init__(self, target, cb=None):
        self.raw = target.strip()
        self.target = re.sub(r"^https?://", "", self.raw).split("/")[0].lower()
        self.cb = cb or log
        self.session = requests.Session() if REQUESTS_OK else None
        if self.session:
            self.session.headers.update({
                "User-Agent": "Mozilla/5.0 RoX-ApT4sec-ONAI/6.0 (Security Research)"
            })
        self.results = {
            "target": self.target, "dns": {}, "whois": {},
            "http_headers": {}, "subdomains": [], "ct_subdomains": [],
            "technologies": [], "emails": [], "metadata": {},
            "ssl_info": {}, "robots_txt": {}, "security_headers": {},
            "reverse_dns": {}, "asn": {}, "geoip": {}, "waf": {},
            "wayback": {}, "shodan": {}, "zone_transfer": [],
            "github_leaks": [],
        }

    # ---- 1. DNS ----
    def dns_enum(self):
        self.cb("[OSINT-01] ◐ DNS Enumeration...", "SCAN")
        if not DNS_OK:
            self.cb("  ✘ dnspython not installed", "WARN"); return
        for rtype in ["A","AAAA","MX","NS","TXT","CNAME","SOA","SRV","CAA"]:
            try:
                ans = dns.resolver.resolve(self.target, rtype, lifetime=5)
                self.results["dns"][rtype] = [str(a) for a in ans]
                self.cb(f"  ✔ {rtype}: {self.results['dns'][rtype][:3]}", "OK")
            except Exception:
                self.results["dns"][rtype] = []

    # ---- 2. WHOIS ----
    def whois_lookup(self):
        self.cb("[OSINT-02] ◐ WHOIS Lookup...", "SCAN")
        if not WHOIS_OK:
            self.cb("  ✘ python-whois not installed", "WARN"); return
        domain = self._extract_root_domain(self.target)
        w = None
        for _ in range(3):
            try:
                w = whois_lib.whois(domain); break
            except Exception:
                time.sleep(1.2)
        if not w: return
        def _s(v):
            if v is None: return ""
            if isinstance(v, list):
                return ", ".join(str(x) for x in v if x)[:200]
            return str(v)
        self.results["whois"] = {
            "domain": domain,
            "registrar": _s(w.registrar),
            "creation_date": _s(w.creation_date),
            "expiration_date": _s(w.expiration_date),
            "name_servers": w.name_servers if isinstance(w.name_servers, list) else [],
            "emails": w.emails if isinstance(w.emails, list) else ([w.emails] if w.emails else []),
            "org": _s(getattr(w, "org", "")),
            "country": _s(getattr(w, "country", "")),
        }
        if self.results["whois"]["registrar"]:
            self.cb(f"  ✔ Registrar: {self.results['whois']['registrar']}", "OK")

    @staticmethod
    def _extract_root_domain(host):
        parts = host.split(".")
        if len(parts) <= 2: return host
        known = {"co","com","net","org","gov","edu","ac"}
        if parts[-2] in known and len(parts) >= 3:
            return ".".join(parts[-3:])
        return ".".join(parts[-2:])

    # ---- 3. HTTP Fingerprint ----
    def http_fingerprint(self):
        self.cb("[OSINT-03] ◐ Deep HTTP Fingerprinting...", "SCAN")
        if not self.session: return
        for scheme in ["https", "http"]:
            try:
                r = self.session.get(f"{scheme}://{self.target}", timeout=10,
                                     verify=False, allow_redirects=True)
                self.results["http_headers"] = {
                    "url": r.url, "status": r.status_code,
                    "server": r.headers.get("Server", ""),
                    "powered_by": r.headers.get("X-Powered-By", ""),
                    "headers": dict(r.headers),
                }
                self.results["technologies"] = self._detect_tech(r)
                self.results["security_headers"] = self._analyze_sec_headers(r.headers)

                if BS4_OK:
                    emails = set(re.findall(
                        r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",
                        r.text[:80000]))
                    self.results["emails"] = list(emails)[:30]
                self.cb(f"  ✔ Server: {r.headers.get('Server','N/A')}", "OK")
                self.cb(f"  ✔ Tech: {self.results['technologies']}", "OK")
                if self.results["emails"]:
                    self.cb(f"  ✔ Emails: {self.results['emails'][:3]}", "OK")
                return
            except Exception as e:
                self.cb(f"  ✘ {scheme}: {e}", "WARN")

    def _detect_tech(self, resp):
        tech = set()
        h = {k.lower(): v.lower() for k, v in resp.headers.items()}
        html = resp.text.lower()[:30000]
        if "server" in h:
            for k in ["apache","nginx","iis","tomcat","cloudflare","gunicorn","openresty","caddy"]:
                if k in h["server"]: tech.add(k.capitalize())
        if "x-powered-by" in h:
            for k in ["php","asp.net","express","next.js","django","rails"]:
                if k in h["x-powered-by"]: tech.add(k)
        indicators = {
            "wordpress":"WordPress","wp-content":"WordPress","joomla":"Joomla",
            "drupal":"Drupal","react":"React","vue.js":"Vue.js","angular":"Angular",
            "jquery":"jQuery","bootstrap":"Bootstrap","laravel":"Laravel",
            "next.js":"Next.js","graphql":"GraphQL",
        }
        for k, v in indicators.items():
            if k in html: tech.add(v)
        if "cf-ray" in h: tech.add("Cloudflare")
        return sorted(list(tech))

    def _analyze_sec_headers(self, headers):
        h = {k.lower(): v for k, v in headers.items()}
        important = {
            "strict-transport-security": "HSTS",
            "content-security-policy": "CSP",
            "x-frame-options": "X-Frame-Options",
            "x-content-type-options": "X-Content-Type-Options",
            "referrer-policy": "Referrer-Policy",
        }
        present, missing = {}, []
        for k, name in important.items():
            if k in h: present[name] = h[k]
            else: missing.append(name)
        return {"present": present, "missing": missing,
                "score": f"{len(present)}/{len(important)}"}

    # ---- 4. Subdomains via wordlist ----
    def subdomain_enum(self):
        self.cb("[OSINT-04] ◐ Subdomain wordlist scan...", "SCAN")
        found = []
        def check(sub):
            fqdn = f"{sub}.{self.target}"
            try: return {"subdomain": fqdn, "ip": socket.gethostbyname(fqdn), "source": "wordlist"}
            except: return None
        with ThreadPoolExecutor(max_workers=30) as ex:
            for r in as_completed([ex.submit(check, s) for s in self.SUBDOMAIN_WORDLIST]):
                res = r.result()
                if res:
                    found.append(res)
                    self.cb(f"  ◆ {res['subdomain']} → {res['ip']}", "FOUND")
        self.results["subdomains"] = found

    # ---- 5. Certificate Transparency ----
    def ct_logs_scan(self):
        self.cb("[OSINT-05] ◐ Certificate Transparency (crt.sh)...", "SCAN")
        if not self.session: return
        try:
            r = self.session.get(f"https://crt.sh/?q=%25.{self.target}&output=json",
                                 timeout=45)
            if r.status_code != 200: return
            subs = set()
            for entry in r.json():
                for n in entry.get("name_value", "").split("\n"):
                    n = n.strip().lower().lstrip("*.")
                    if n.endswith(self.target) and n != self.target:
                        subs.add(n)
            self.results["ct_subdomains"] = [{"subdomain": s, "source": "crt.sh"} for s in sorted(subs)]
            existing = {s["subdomain"] for s in self.results["subdomains"]}
            for s in self.results["ct_subdomains"]:
                if s["subdomain"] not in existing:
                    self.results["subdomains"].append(s)
                    self.cb(f"  ◆ [CT] {s['subdomain']}", "FOUND")
        except Exception as e:
            self.cb(f"  ✘ CT failed: {e}", "WARN")

    # ---- 6. Wayback ----
    def wayback_scan(self):
        self.cb("[OSINT-06] ◐ Wayback Machine...", "SCAN")
        if not self.session: return
        try:
            params = {"url": f"{self.target}/*", "output": "json",
                      "limit": 500, "collapse": "urlkey",
                      "fl": "original,timestamp,statuscode"}
            r = self.session.get("http://web.archive.org/cdx/search/cdx",
                                 params=params, timeout=30)
            if r.status_code != 200: return
            data = r.json()
            urls = []
            if len(data) > 1:
                for row in data[1:]:
                    if len(row) >= 3:
                        urls.append({"url": row[0], "timestamp": row[1], "status": row[2]})
            keywords = ["admin","login","api","backup","config",".git",
                        "wp-admin","phpmyadmin",".env",".sql",".bak","debug"]
            interesting = set()
            for u in urls:
                ul = u["url"].lower()
                for kw in keywords:
                    if kw in ul:
                        interesting.add(u["url"]); break
            self.results["wayback"] = {
                "total_urls": len(urls), "sample": urls[:20],
                "interesting": sorted(interesting)[:50],
            }
            self.cb(f"  ✔ {len(urls)} archived URLs", "OK")
            if interesting:
                self.cb(f"  ◆ Interesting: {len(interesting)}", "FOUND")
        except Exception as e:
            self.cb(f"  ✘ Wayback: {e}", "WARN")

    # ---- 7. Reverse DNS + GeoIP ----
    def reverse_dns_geoip(self):
        self.cb("[OSINT-07] ◐ Reverse DNS + GeoIP...", "SCAN")
        try:
            ip = socket.gethostbyname(self.target)
        except Exception as e:
            self.cb(f"  ✘ resolve failed: {e}", "WARN"); return
        try:
            r = socket.gethostbyaddr(ip)
            self.results["reverse_dns"] = {"ip": ip, "hostname": r[0]}
            self.cb(f"  ✔ Reverse: {r[0]}", "OK")
        except: pass
        try:
            r = self.session.get(
                f"http://ip-api.com/json/{ip}?fields=status,country,countryCode,city,isp,org,as,asname",
                timeout=10)
            d = r.json()
            if d.get("status") == "success":
                self.results["asn"] = {"as": d.get("as"), "asname": d.get("asname")}
                self.results["geoip"] = {
                    "country": d.get("country"), "city": d.get("city"),
                    "isp": d.get("isp"), "org": d.get("org"),
                }
                self.cb(f"  ✔ ASN: {d.get('as')}", "OK")
                self.cb(f"  ✔ GeoIP: {d.get('country')}/{d.get('city')}", "OK")
        except Exception as e:
            self.cb(f"  ✘ geoip: {e}", "WARN")

    # ---- 8. WAF ----
    def waf_detect(self):
        self.cb("[OSINT-08] ◐ WAF Detection...", "SCAN")
        sigs = {
            "Cloudflare": ["cloudflare","cf-ray","__cfduid"],
            "AWS WAF": ["x-amz-cf-id","awselb"],
            "Akamai": ["akamai","ak-bmsc"],
            "Sucuri": ["sucuri","x-sucuri-id"],
            "Incapsula": ["incap_ses","visid_incap"],
            "F5 BIG-IP": ["bigip"],
            "Imperva": ["imperva"],
        }
        detected = []
        try:
            r = self.session.get(f"https://{self.target}", timeout=10, verify=False)
            combined = (str(r.headers) + str(r.cookies) + r.text[:5000]).lower()
            for waf, ss in sigs.items():
                for s in ss:
                    if s in combined:
                        detected.append({"waf": waf, "signature": s})
                        self.cb(f"  ◆ WAF: {waf}", "FOUND"); break
            self.results["waf"] = {"detected": detected, "count": len(detected)}
            if not detected:
                self.cb("  ⚪ No WAF detected", "INFO")
        except Exception as e:
            self.cb(f"  ✘ WAF failed: {e}", "WARN")

    # ---- 9. Shodan ----
    def shodan_scan(self):
        self.cb("[OSINT-09] ◐ Shodan...", "SCAN")
        if not SHODAN_API_KEY:
            self.cb("  ⚠ SHODAN_API_KEY not set", "WARN"); return
        try: ip = socket.gethostbyname(self.target)
        except: ip = self.target
        try:
            r = self.session.get(f"https://api.shodan.io/shodan/host/{ip}",
                                 params={"key": SHODAN_API_KEY}, timeout=20)
            if r.status_code != 200:
                self.cb(f"  ✘ Shodan HTTP {r.status_code}", "WARN"); return
            d = r.json()
            self.results["shodan"] = {
                "ip": d.get("ip_str"), "org": d.get("org"),
                "ports": d.get("ports", []),
                "vulns": list(d.get("vulns", {}).keys()),
                "services": [{"port": s.get("port"),
                              "product": s.get("product"),
                              "version": s.get("version")}
                             for s in d.get("data", [])[:20]],
            }
            self.cb(f"  ✔ Ports: {d.get('ports', [])}", "OK")
        except Exception as e:
            self.cb(f"  ✘ Shodan: {e}", "WARN")

    # ---- 10. Zone transfer ----
    def zone_transfer(self):
        self.cb("[OSINT-10] ◐ DNS Zone Transfer...", "SCAN")
        if not DNS_OK: return
        ns_records = self.results["dns"].get("NS", [])
        for ns in ns_records[:3]:
            ns = str(ns).rstrip(".")
            try:
                zone = dns.zone.from_xfr(dns.query.xfr(ns, self.target, timeout=10))
                records = []
                for name, node in zone.nodes.items():
                    for rdataset in node.rdatasets:
                        for rdata in rdataset:
                            records.append(f"{name} → {rdata}")
                self.results["zone_transfer"].append({
                    "nameserver": ns, "success": True,
                    "records_count": len(records), "sample": records[:30]})
                self.cb(f"  ☠ ZONE TRANSFER SUCCESS via {ns}!", "CRIT")
            except Exception:
                self.results["zone_transfer"].append({"nameserver": ns, "success": False})
                self.cb(f"  ⚪ AXFR refused by {ns}", "INFO")

    # ---- 11. GitHub leaks ----
    def github_leaks(self):
        self.cb("[OSINT-11] ◐ GitHub Leak Scan...", "SCAN")
        headers = {"Authorization": f"token {GITHUB_TOKEN}"} if GITHUB_TOKEN else {}
        queries = [f'"{self.target}" password', f'"{self.target}" api_key',
                   f'"{self.target}" secret', f'"{self.target}" .env']
        leaked = []
        try:
            for q in queries:
                r = self.session.get("https://api.github.com/search/code",
                                     params={"q": q, "per_page": 5},
                                     headers=headers, timeout=20)
                if r.status_code == 403:
                    self.cb("  ⚠ GitHub rate limit", "WARN"); break
                if r.status_code != 200: continue
                for item in r.json().get("items", [])[:5]:
                    leaked.append({
                        "query": q,
                        "repo": item.get("repository", {}).get("full_name"),
                        "file": item.get("path"),
                        "url": item.get("html_url"),
                    })
                time.sleep(2)
            self.results["github_leaks"] = leaked
            if leaked: self.cb(f"  ◆ {len(leaked)} potential leaks!", "FOUND")
        except Exception as e:
            self.cb(f"  ✘ GitHub: {e}", "WARN")

    # ---- 12. SSL ----
    def ssl_info(self):
        self.cb("[OSINT-12] ◐ SSL/TLS Analysis...", "SCAN")
        try:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
            with socket.create_connection((self.target, 443), timeout=8) as sock:
                with ctx.wrap_socket(sock, server_hostname=self.target) as ssock:
                    cert = ssock.getpeercert()
                    subj = dict(x[0] for x in cert.get("subject", ()))
                    iss = dict(x[0] for x in cert.get("issuer", ()))
                    san = [v for k, v in cert.get("subjectAltName", ()) if k == "DNS"]
                    self.results["ssl_info"] = {
                        "protocol": ssock.version(),
                        "cipher": ssock.cipher()[0] if ssock.cipher() else "N/A",
                        "subject": subj.get("commonName", self.target),
                        "issuer": iss.get("organizationName", iss.get("commonName","Unknown")),
                        "not_after": cert.get("notAfter",""),
                        "san_count": len(san),
                    }
                    self.cb(f"  ✔ Protocol: {ssock.version()}", "OK")
                    self.cb(f"  ✔ Issuer: {self.results['ssl_info']['issuer']}", "OK")
        except Exception as e:
            self.cb(f"  ✘ SSL: {e}", "WARN")

    # ---- 13. robots.txt ----
    def check_robots(self):
        self.cb("[OSINT-13] ◐ robots.txt...", "SCAN")
        for scheme in ["https", "http"]:
            try:
                r = self.session.get(f"{scheme}://{self.target}/robots.txt",
                                     timeout=8, verify=False)
                if r.status_code == 200:
                    self.results["robots_txt"] = {
                        "content": r.text[:3000],
                        "disallowed": re.findall(r"Disallow:\s*(.+)", r.text),
                    }
                    self.cb(f"  ✔ robots.txt found", "OK")
                    return
            except: pass

    # ---- MASTER ----
    def run_all(self):
        self.dns_enum()
        self.whois_lookup()
        self.http_fingerprint()
        self.reverse_dns_geoip()
        self.ssl_info()
        self.ct_logs_scan()
        self.subdomain_enum()
        self.check_robots()
        self.wayback_scan()
        self.waf_detect()
        self.zone_transfer()
        self.shodan_scan()
        self.github_leaks()
        return self.results


# ══════════════════════════════════════════════════════════════════════
# MODULE 2 : NMAP SCANNER
# ══════════════════════════════════════════════════════════════════════
class AdvancedNmap:
    def __init__(self, target, cb=None):
        self.target = target
        self.cb = cb or log
        self.results = {"hosts": [], "scan_stats": {}}
        if NMAP_OK:
            try: self.nm = nmap.PortScanner()
            except: self.nm = None
        else:
            self.nm = None

    def quick_scan(self):
        return self._scan("1-1000", "-sV -T4 --open")

    def full_scan(self):
        return self._scan("1-65535", "-sV -sC -T4 -A --open")

    def vuln_scan(self):
        return self._scan("1-10000", "-sV -T4 --script vuln,auth,default --open")

    def _scan(self, ports, arguments):
        if not self.nm:
            self.cb("[NMAP] ✘ python-nmap or nmap binary missing", "ERROR")
            return self.results
        try:
            self.cb(f"[NMAP] ◐ Scanning {ports} ports...", "SCAN")
            start = time.time()
            self.nm.scan(hosts=self.target, ports=ports, arguments=arguments)
            elapsed = time.time() - start
            for host in self.nm.all_hosts():
                hinfo = {"host": host, "state": self.nm[host].state(),
                         "os": [], "ports": []}
                if "osmatch" in self.nm[host]:
                    for osm in self.nm[host]["osmatch"]:
                        hinfo["os"].append({"name": osm.get("name"),
                                            "accuracy": osm.get("accuracy")})
                for proto in self.nm[host].all_protocols():
                    for port in sorted(self.nm[host][proto].keys()):
                        p = self.nm[host][proto][port]
                        if p.get("state") != "open": continue
                        pinfo = {
                            "port": port, "protocol": proto,
                            "service": p.get("name",""),
                            "product": p.get("product",""),
                            "version": p.get("version",""),
                            "cpe": p.get("cpe",""),
                            "scripts": p.get("script", {}),
                        }
                        hinfo["ports"].append(pinfo)
                        svc = f"{pinfo['service']} {pinfo['product']} {pinfo['version']}".strip()
                        self.cb(f"  ◆ {port}/{proto} → {svc}", "FOUND")
                self.results["hosts"].append(hinfo)
            self.results["scan_stats"] = {
                "elapsed_seconds": round(elapsed, 2),
                "hosts_up": len(self.nm.all_hosts()),
            }
            self.cb(f"  ✔ Scan done in {elapsed:.2f}s", "OK")
        except Exception as e:
            self.cb(f"  ✘ Nmap: {e}", "ERROR")
        return self.results


# ══════════════════════════════════════════════════════════════════════
# MODULE 3 : CVE ENGINE (NVD + ExploitDB)
# ══════════════════════════════════════════════════════════════════════
class RealCVEEngine:
    NVD_API = "https://services.nvd.nist.gov/rest/json/cves/2.0"
    CACHE_DB = "cve_cache.db"
    CACHE_TTL_HOURS = 24

    CPE_MAP = {
        "apache": ("apache","http_server"), "httpd": ("apache","http_server"),
        "nginx": ("nginx","nginx"), "openssh": ("openbsd","openssh"),
        "openssl": ("openssl","openssl"), "mysql": ("oracle","mysql"),
        "postgresql": ("postgresql","postgresql"),
        "iis": ("microsoft","internet_information_services"),
        "tomcat": ("apache","tomcat"), "php": ("php","php"),
        "wordpress": ("wordpress","wordpress"),
        "drupal": ("drupal","drupal"), "redis": ("redis","redis"),
        "mongodb": ("mongodb","mongodb"),
        "elasticsearch": ("elastic","elasticsearch"),
        "vsftpd": ("vsftpd_project","vsftpd"),
        "samba": ("samba","samba"), "exim": ("exim","exim"),
        "postfix": ("postfix","postfix"),
    }

    def __init__(self, cb=None, nvd_api_key=None):
        self.cb = cb or log
        self.nvd_api_key = nvd_api_key or NVD_API_KEY
        self.delay = 0.7 if self.nvd_api_key else 6.5
        self.session = requests.Session() if REQUESTS_OK else None
        if self.session:
            self.session.headers.update({"User-Agent":"SAEED-ONAI/6.0",
                                          "Accept":"application/json"})
            if self.nvd_api_key:
                self.session.headers["apiKey"] = self.nvd_api_key
        self._init_cache()
        self._last_nvd_call = 0
        self._lock = threading.Lock()

    def _init_cache(self):
        self.conn = sqlite3.connect(self.CACHE_DB, check_same_thread=False)
        self.conn.execute("""CREATE TABLE IF NOT EXISTS cve_cache (
            cache_key TEXT PRIMARY KEY, payload TEXT, ts REAL)""")
        self.conn.commit()

    def _cache_get(self, key):
        try:
            cur = self.conn.execute(
                "SELECT payload, ts FROM cve_cache WHERE cache_key=?", (key,))
            row = cur.fetchone()
            if not row: return None
            payload, ts = row
            if time.time() - ts > self.CACHE_TTL_HOURS * 3600:
                self.conn.execute("DELETE FROM cve_cache WHERE cache_key=?", (key,))
                self.conn.commit(); return None
            return json.loads(payload)
        except: return None

    def _cache_set(self, key, value):
        try:
            self.conn.execute(
                "INSERT OR REPLACE INTO cve_cache VALUES (?,?,?)",
                (key, json.dumps(value, default=str), time.time()))
            self.conn.commit()
        except: pass

    def _rate_limit(self):
        with self._lock:
            elapsed = time.time() - self._last_nvd_call
            if elapsed < self.delay:
                time.sleep(self.delay - elapsed)
            self._last_nvd_call = time.time()

    def normalize_cpe(self, product, version=""):
        if not product: return None
        p = product.lower().strip()
        vendor, prod_cpe = None, None
        for k, (v, pr) in self.CPE_MAP.items():
            if k in p: vendor, prod_cpe = v, pr; break
        if not vendor:
            parts = p.split()
            vendor = parts[0] if parts else "unknown"
            prod_cpe = "_".join(parts)
        ver = (version or "*").strip()
        if ver.lower() in ("", "unknown", "none", "n/a"): ver = "*"
        ver = re.sub(r"[^a-zA-Z0-9._\-]", "_", ver)
        return f"cpe:2.3:a:{vendor}:{prod_cpe}:{ver}:*:*:*:*:*:*:*"

    def search_by_cpe(self, product, version=""):
        cpe = self.normalize_cpe(product, version)
        if not cpe: return []
        ck = f"cpe::{cpe}"
        cached = self._cache_get(ck)
        if cached is not None:
            self.cb(f"  ⚡ [CACHE] {cpe}", "INFO"); return cached
        self.cb(f"  ◐ [NVD] {cpe}", "SCAN")
        self._rate_limit()
        try:
            r = self.session.get(self.NVD_API,
                                 params={"cpeName": cpe, "resultsPerPage": 50},
                                 timeout=30)
            if r.status_code == 403:
                self.cb("  ⚠ NVD 403 — sleeping 35s", "WARN"); time.sleep(35)
                r = self.session.get(self.NVD_API,
                                     params={"cpeName": cpe, "resultsPerPage": 50},
                                     timeout=30)
            if r.status_code != 200: return []
        except Exception as e:
            self.cb(f"  ✘ NVD: {e}", "ERROR"); return []
        findings = self._parse_nvd(r.json(), cpe=cpe, source="NVD-CPE")
        self._cache_set(ck, findings)
        return findings

    def _parse_nvd(self, data, cpe=None, source="NVD"):
        out = []
        for v in data.get("vulnerabilities", []):
            cve = v.get("cve", {})
            cid = cve.get("id")
            if not cid: continue
            if cve.get("vulnStatus", "") == "Rejected": continue
            desc = ""
            for d in cve.get("descriptions", []):
                if d.get("lang") == "en":
                    desc = d.get("value",""); break
            score = severity = vector = cvss_v = None
            metrics = cve.get("metrics", {})
            for k, ver in [("cvssMetricV31","3.1"),("cvssMetricV30","3.0"),("cvssMetricV2","2.0")]:
                if k in metrics and metrics[k]:
                    m = metrics[k][0]; cvss = m.get("cvssData", {})
                    score = cvss.get("baseScore")
                    severity = cvss.get("baseSeverity") or m.get("baseSeverity")
                    vector = cvss.get("vectorString")
                    cvss_v = ver; break
            cwe = []
            for w in cve.get("weaknesses", []):
                for d in w.get("description", []):
                    val = d.get("value","")
                    if val.startswith("CWE") and val not in cwe: cwe.append(val)
            refs = [r["url"] for r in cve.get("references", [])]
            out.append({
                "cve_id": cid, "description": desc[:800],
                "cvss_score": score, "severity": severity,
                "cvss_version": cvss_v, "vector": vector, "cwe": cwe,
                "published": cve.get("published"),
                "references": refs[:6], "source": source,
                "matched_cpe": cpe,
            })
        return out

    def exploitdb_search(self, cve_id):
        ck = f"edb::{cve_id}"
        cached = self._cache_get(ck)
        if cached is not None: return cached
        exploits = []
        try:
            url = "https://gitlab.com/api/v4/projects/exploit-database%2Fexploitdb/search"
            r = self.session.get(url, params={"scope": "blobs", "search": cve_id},
                                 timeout=20)
            if r.status_code == 200:
                for hit in r.json()[:10]:
                    exploits.append({
                        "path": hit.get("path"),
                        "url": f"https://gitlab.com/exploit-database/exploitdb/-/blob/main/{hit.get('path')}"
                    })
        except: pass
        self._cache_set(ck, exploits)
        return exploits

    def lookup_service(self, product, version):
        if not product: return []
        findings = {}
        for c in self.search_by_cpe(product, version):
            findings[c["cve_id"]] = c
        out = list(findings.values())
        out.sort(key=lambda x: x.get("cvss_score") or 0, reverse=True)
        for f in out[:8]:
            edb = self.exploitdb_search(f["cve_id"])
            f["exploits"] = edb
            if edb: self.cb(f"    💥 PoC: {f['cve_id']} ({len(edb)})", "FOUND")
        return out

    def lookup_nmap_results(self, nmap_data):
        self.cb("\n[CVE] ═══ NVD Intelligence ═══", "SCAN")
        if self.nvd_api_key: self.cb("[CVE] ✓ NVD key active", "OK")
        else: self.cb("[CVE] ⚠ No NVD key — 6.5s rate limit", "WARN")
        all_cves, seen = [], set()
        for host in nmap_data.get("hosts", []):
            for port in host["ports"]:
                product = port.get("product","")
                version = port.get("version","")
                if not product: continue
                self.cb(f"\n[CVE] ◐ Port {port['port']} → {product} {version}", "SCAN")
                for f in self.lookup_service(product, version):
                    if f["cve_id"] in seen: continue
                    seen.add(f["cve_id"])
                    f["port"] = port["port"]
                    all_cves.append(f)
        return all_cves


# ══════════════════════════════════════════════════════════════════════
# MODULE 4 : AI ANALYZER (Ollama)
# ══════════════════════════════════════════════════════════════════════
class AIAnalyzer:
    def __init__(self, cb=None):
        self.cb = cb or log
        self.session = requests.Session() if REQUESTS_OK else None

    def is_available(self):
        try:
            r = self.session.get(f"{OLLAMA_HOST}/api/tags", timeout=3)
            return r.status_code == 200
        except: return False

    def analyze(self, context, prompt=None):
        if not self.session:
            self.cb("[AI] ✘ requests missing", "ERROR"); return ""
        if not self.is_available():
            self.cb("[AI] ✘ Ollama not reachable", "WARN"); return ""
        system = ("You are an elite cybersecurity analyst. Analyze the following "
                  "OSINT/scan data and produce a concise, prioritized threat "
                  "assessment in Arabic with English technical terms. Focus on: "
                  "critical risks, exploitation paths, and remediation priorities.")
        user = prompt or "حلل البيانات التالية وأعطني تقريراً أمنياً مختصراً ومرتباً بالأولوية:\n\n"
        try:
            r = self.session.post(
                f"{OLLAMA_HOST}/api/generate",
                json={"model": AI_MODEL, "prompt": user + json.dumps(context, default=str)[:6000],
                      "system": system, "stream": False},
                timeout=180)
            if r.status_code == 200:
                return r.json().get("response", "")
            self.cb(f"[AI] HTTP {r.status_code}", "WARN")
        except Exception as e:
            self.cb(f"[AI] {e}", "ERROR")
        return ""


# ══════════════════════════════════════════════════════════════════════
# CYBERPUNK GUI
# ══════════════════════════════════════════════════════════════════════
class CyberGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("RoX ApT4sec ONAI v6.0 — Cyberspace OSINT Framework")
        self.root.geometry("1500x900")
        self.root.minsize(1200, 720)
        self.root.configure(bg=Cyber.VOID)

        self.target_var = tk.StringVar()
        self.status_var = tk.StringVar(value="● IDLE")
        self.progress_var = tk.DoubleVar(value=0.0)
        self.scan_thread = None
        self.scanning = False
        self.results = {"osint": {}, "nmap": {}, "cve": [], "ai": ""}

        self._setup_styles()
        self._build_ui()
        LOG.subscribe(self._log_to_console)

    # ---------- Styles ----------
    def _setup_styles(self):
        s = ttk.Style()
        try: s.theme_use("clam")
        except: pass
        s.configure("Cyber.TNotebook", background=Cyber.VOID, borderwidth=0)
        s.configure("Cyber.TNotebook.Tab", background=Cyber.DARK_MATTER,
                    foreground=Cyber.CYAN_DIM, padding=[18, 8],
                    font=("Consolas", 10, "bold"), borderwidth=0)
        s.map("Cyber.TNotebook.Tab",
              background=[("selected", Cyber.PANEL)],
              foreground=[("selected", Cyber.NEON_CYAN)])
        s.configure("Cyber.Horizontal.TProgressbar",
                    troughcolor=Cyber.DARK_MATTER,
                    background=Cyber.NEON_CYAN,
                    borderwidth=0, lightcolor=Cyber.NEON_CYAN,
                    darkcolor=Cyber.NEON_CYAN)

    # ---------- UI ----------
    def _build_ui(self):
        # === HEADER ===
        header = tk.Frame(self.root, bg=Cyber.VOID, height=90)
        header.pack(fill="x", side="top")
        header.pack_propagate(False)

        title = tk.Label(header, text="⚡ Web Application Security v6.0 ⚡",
                         font=("Consolas", 22, "bold"),
                         fg=Cyber.NEON_CYAN, bg=Cyber.VOID)
        title.pack(side="left", padx=24, pady=18)

        subtitle = tk.Label(header,
                            text="CYBERSPACE OSINT FRAMEWORK  ►  NVD + CIRCL + ExploitDB + Shodan + crt.sh",
                            font=("Consolas", 9),
                            fg=Cyber.CYAN_DIM, bg=Cyber.VOID)
        subtitle.pack(side="left", padx=8, pady=24)

        self.status_lbl = tk.Label(header, textvariable=self.status_var,
                                   font=("Consolas", 11, "bold"),
                                   fg=Cyber.MATRIX_GREEN, bg=Cyber.VOID)
        self.status_lbl.pack(side="right", padx=24)

        # neon line
        line = tk.Frame(self.root, bg=Cyber.NEON_CYAN, height=1)
        line.pack(fill="x")

        # === CONTROL PANEL ===
        ctrl = tk.Frame(self.root, bg=Cyber.NEBULA, height=110)
        ctrl.pack(fill="x")
        ctrl.pack_propagate(False)

        tk.Label(ctrl, text="TARGET  ►",
                 font=("Consolas", 11, "bold"),
                 fg=Cyber.NEON_MAGENTA, bg=Cyber.NEBULA).pack(side="left", padx=(24, 8), pady=32)

        entry_frame = tk.Frame(ctrl, bg=Cyber.NEON_CYAN, bd=0)
        entry_frame.pack(side="left", pady=28)
        self.target_entry = tk.Entry(entry_frame, textvariable=self.target_var,
                                     font=("Consolas", 12), width=42,
                                     bg=Cyber.DEEP_SPACE, fg=Cyber.NEON_CYAN,
                                     insertbackground=Cyber.NEON_CYAN,
                                     relief="flat", bd=0)
        self.target_entry.pack(padx=2, pady=2, ipady=8)
        self.target_entry.bind("<Return>", lambda e: self._start_scan())

        # Buttons
        self._mk_btn(ctrl, "▶ FULL SCAN", Cyber.NEON_CYAN, self._start_scan).pack(side="left", padx=8)
        self._mk_btn(ctrl, "◐ OSINT ONLY", Cyber.MATRIX_GREEN, self._start_osint_only).pack(side="left", padx=4)
        self._mk_btn(ctrl, "◈ NMAP", Cyber.AMBER, self._start_nmap_only).pack(side="left", padx=4)
        self._mk_btn(ctrl, "◉ CVE", Cyber.NEON_MAGENTA, self._start_cve_only).pack(side="left", padx=4)
        self._mk_btn(ctrl, "◈ AI", Cyber.PLASMA, self._start_ai_only).pack(side="left", padx=4)
        self._mk_btn(ctrl, "⬇ EXPORT", Cyber.CYAN_DIM, self._export_json).pack(side="right", padx=8)
        self._mk_btn(ctrl, "■ STOP", Cyber.DANGER, self._stop_scan).pack(side="right", padx=4)

        # Progress bar
        self.progress = ttk.Progressbar(self.root, variable=self.progress_var,
                                        maximum=100, style="Cyber.Horizontal.TProgressbar")
        self.progress.pack(fill="x", padx=0, pady=0, ipady=2)

        # === MAIN PANE ===
        main = tk.Frame(self.root, bg=Cyber.VOID)
        main.pack(fill="both", expand=True, padx=12, pady=12)

        # LEFT: console
        left = tk.Frame(main, bg=Cyber.PANEL,
                        highlightbackground=Cyber.NEON_CYAN,
                        highlightthickness=1)
        left.pack(side="left", fill="both", expand=True, padx=(0, 8))

        tk.Label(left, text="◉ LIVE CONSOLE",
                 font=("Consolas", 10, "bold"),
                 fg=Cyber.NEON_CYAN, bg=Cyber.PANEL).pack(anchor="w", padx=10, pady=(8, 0))

        self.console = scrolledtext.ScrolledText(
            left, bg=Cyber.DEEP_SPACE, fg=Cyber.TEXT,
            font=("Consolas", 10), insertbackground=Cyber.NEON_CYAN,
            relief="flat", bd=0, wrap="word")
        self.console.pack(fill="both", expand=True, padx=10, pady=10)
        for level, color in [
            ("INFO", Cyber.NEON_CYAN), ("OK", Cyber.MATRIX_GREEN),
            ("WARN", Cyber.AMBER), ("ERROR", Cyber.DANGER),
            ("FOUND", Cyber.NEON_MAGENTA), ("SCAN", Cyber.NEON_CYAN),
            ("CRIT", Cyber.DANGER), ("AI", Cyber.PLASMA),
        ]:
            self.console.tag_config(level, foreground=color)
        self.console.tag_config("TS", foreground=Cyber.TEXT_DIM)

        # RIGHT: tabs
        right = tk.Frame(main, bg=Cyber.VOID, width=520)
        right.pack(side="right", fill="both")
        right.pack_propagate(False)

        self.notebook = ttk.Notebook(right, style="Cyber.TNotebook")
        self.notebook.pack(fill="both", expand=True)

        self._tab("📊 Summary", self._build_summary_tab)
        self._tab("🛰 OSINT", self._build_osint_tab)
        self._tab("🔍 Nmap", self._build_nmap_tab)
        self._tab("☠ CVE", self._build_cve_tab)
        self._tab("🧠 AI", self._build_ai_tab)

        # Footer
        footer = tk.Frame(self.root, bg=Cyber.VOID, height=26)
        footer.pack(fill="x", side="bottom")
        tk.Label(footer, text="⚠️  For Authorized Security Testing ONLY",
                 font=("Consolas", 8), fg=Cyber.AMBER, bg=Cyber.VOID).pack(side="left", padx=24)
        tk.Label(footer, text="v6.0 // built with ☠ for cyberspace",
                 font=("Consolas", 8), fg=Cyber.CYAN_DIM, bg=Cyber.VOID).pack(side="right", padx=24)

    def _mk_btn(self, parent, text, color, cmd):
        b = tk.Button(parent, text=text, command=cmd,
                      font=("Consolas", 9, "bold"),
                      bg=Cyber.DARK_MATTER, fg=color,
                      activebackground=color, activeforeground=Cyber.VOID,
                      relief="flat", bd=0, padx=14, pady=8,
                      cursor="hand2")
        b.bind("<Enter>", lambda e, w=b, c=color: w.configure(bg=c, fg=Cyber.VOID))
        b.bind("<Leave>", lambda e, w=b, c=color: w.configure(bg=Cyber.DARK_MATTER, fg=c))
        return b

    def _tab(self, name, builder):
        frame = tk.Frame(self.notebook, bg=Cyber.PANEL)
        self.notebook.add(frame, text=name)
        builder(frame)
        return frame

    # ---------- Tabs ----------
    def _build_summary_tab(self, parent):
        self.summary_txt = scrolledtext.ScrolledText(
            parent, bg=Cyber.DEEP_SPACE, fg=Cyber.TEXT,
            font=("Consolas", 10), relief="flat", bd=0, wrap="word")
        self.summary_txt.pack(fill="both", expand=True, padx=8, pady=8)
        self._write(self.summary_txt, "═══ SUMMARY ═══\n> Run a scan to populate this panel.\n",
                    Cyber.NEON_CYAN)

    def _build_osint_tab(self, parent):
        self.osint_txt = scrolledtext.ScrolledText(
            parent, bg=Cyber.DEEP_SPACE, fg=Cyber.TEXT,
            font=("Consolas", 9), relief="flat", bd=0, wrap="word")
        self.osint_txt.pack(fill="both", expand=True, padx=8, pady=8)

    def _build_nmap_tab(self, parent):
        self.nmap_txt = scrolledtext.ScrolledText(
            parent, bg=Cyber.DEEP_SPACE, fg=Cyber.TEXT,
            font=("Consolas", 9), relief="flat", bd=0, wrap="word")
        self.nmap_txt.pack(fill="both", expand=True, padx=8, pady=8)

    def _build_cve_tab(self, parent):
        self.cve_txt = scrolledtext.ScrolledText(
            parent, bg=Cyber.DEEP_SPACE, fg=Cyber.TEXT,
            font=("Consolas", 9), relief="flat", bd=0, wrap="word")
        self.cve_txt.pack(fill="both", expand=True, padx=8, pady=8)

    def _build_ai_tab(self, parent):
        top = tk.Frame(parent, bg=Cyber.PANEL); top.pack(fill="x")
        self.ai_status = tk.Label(top, text="◈ Ollama: checking...",
                                   font=("Consolas", 9, "bold"),
                                   fg=Cyber.PLASMA, bg=Cyber.PANEL)
        self.ai_status.pack(anchor="w", padx=10, pady=6)
        self.ai_txt = scrolledtext.ScrolledText(
            parent, bg=Cyber.DEEP_SPACE, fg=Cyber.TEXT,
            font=("Consolas", 10), relief="flat", bd=0, wrap="word")
        self.ai_txt.pack(fill="both", expand=True, padx=8, pady=8)
        threading.Thread(target=self._check_ai, daemon=True).start()

    def _check_ai(self):
        ai = AIAnalyzer()
        if ai.is_available():
            self.ai_status.configure(text=f"◈ Ollama ONLINE · model: {AI_MODEL}",
                                     fg=Cyber.MATRIX_GREEN)
        else:
            self.ai_status.configure(text="◈ Ollama OFFLINE — run: ollama serve",
                                     fg=Cyber.DANGER)

    # ---------- Console write ----------
    def _write(self, widget, text, color=None):
        try:
            widget.insert("end", text, (color,) if color else ())
            widget.see("end")
        except: pass

    def _log_to_console(self, ts, level, msg):
        def _do():
            self.console.insert("end", f"[{ts}] ", "TS")
            self.console.insert("end", f"[{level:5}] ", level)
            self.console.insert("end", f"{msg}\n", level)
            self.console.see("end")
        try: self.root.after(0, _do)
        except: pass

    # ---------- Actions ----------
    def _set_status(self, text, color):
        def _do():
            self.status_var.set(text)
            self.status_lbl.configure(fg=color)
        self.root.after(0, _do)

    def _set_progress(self, val):
        self.root.after(0, lambda: self.progress_var.set(val))

    def _start_scan(self):
        target = self.target_var.get().strip()
        if not target:
            messagebox.showwarning("Missing", "Enter a target domain/IP"); return
        if self.scanning:
            messagebox.showinfo("Busy", "A scan is already running."); return
        self.scanning = True
        self.console.delete("1.0", "end")
        self._set_status("● SCANNING...", Cyber.AMBER)
        self._set_progress(0)
        self.scan_thread = threading.Thread(target=self._run_full, args=(target,), daemon=True)
        self.scan_thread.start()

    def _start_osint_only(self):
        target = self.target_var.get().strip()
        if not target: return
        if self.scanning: return
        self.scanning = True
        self.console.delete("1.0", "end")
        self._set_status("● OSINT...", Cyber.MATRIX_GREEN)
        threading.Thread(target=self._run_osint, args=(target,), daemon=True).start()

    def _start_nmap_only(self):
        target = self.target_var.get().strip()
        if not target or self.scanning: return
        self.scanning = True
        self._set_status("● NMAP...", Cyber.AMBER)
        threading.Thread(target=self._run_nmap, args=(target,), daemon=True).start()

    def _start_cve_only(self):
        if self.scanning: return
        if not self.results["nmap"]:
            messagebox.showinfo("Info", "Run NMAP first to get service fingerprints.")
            return
        self.scanning = True
        self._set_status("● CVE...", Cyber.NEON_MAGENTA)
        threading.Thread(target=self._run_cve, daemon=True).start()

    def _start_ai_only(self):
        if self.scanning: return
        if not self.results["osint"] and not self.results["cve"]:
            messagebox.showinfo("Info", "Run a scan first.")
            return
        self.scanning = True
        self._set_status("● AI...", Cyber.PLASMA)
        threading.Thread(target=self._run_ai, daemon=True).start()

    def _stop_scan(self):
        if self.scanning:
            self.scanning = False
            log("⚠ Stop requested by user", "WARN")
            self._set_status("● STOPPED", Cyber.DANGER)

    def _export_json(self):
        if not any(self.results.values()):
            messagebox.showinfo("Empty", "No results to export."); return
        path = filedialog.asksaveasfilename(
            defaultextension=".json", initialdir=REPORT_DIR,
            initialfile=f"rox_report_{int(time.time())}.json",
            filetypes=[("JSON", "*.json")])
        if not path: return
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.results, f, indent=4, ensure_ascii=False, default=str)
        messagebox.showinfo("Saved", f"Report saved:\n{path}")

    # ---------- Runners ----------
    def _run_full(self, target):
        try:
            self._set_progress(5)
            self._run_osint(target)
            if not self.scanning: return
            self._set_progress(45)
            self._run_nmap(target)
            if not self.scanning: return
            self._set_progress(75)
            self._run_cve()
            if not self.scanning: return
            self._set_progress(92)
            self._run_ai()
            self._set_progress(100)
            self._set_status("✔ COMPLETE", Cyber.MATRIX_GREEN)
        except Exception as e:
            log(f"FATAL: {e}\n{traceback.format_exc()}", "ERROR")
            self._set_status("✘ ERROR", Cyber.DANGER)
        finally:
            self.scanning = False

    def _run_osint(self, target):
        log(f"\n╔══ OSINT PHASE ══ target: {target} ══╗", "SCAN")
        o = AdvancedOSINT(target, cb=log)
        try:
            self.results["osint"] = o.run_all()
        except Exception as e:
            log(f"OSINT error: {e}", "ERROR")
        self._render_osint()
        self._render_summary()

    def _run_nmap(self, target):
        log(f"\n╔══ NMAP PHASE ══ {target} ══╗", "SCAN")
        n = AdvancedNmap(target, cb=log)
        try:
            self.results["nmap"] = n.quick_scan()
        except Exception as e:
            log(f"Nmap error: {e}", "ERROR")
        self._render_nmap()
        self._render_summary()

    def _run_cve(self):
        if not self.results["nmap"]:
            log("[CVE] ✘ No nmap data. Run NMAP first.", "WARN"); return
        log("\n╔══ CVE PHASE ══╗", "SCAN")
        engine = RealCVEEngine(cb=log)
        try:
            self.results["cve"] = engine.lookup_nmap_results(self.results["nmap"])
        except Exception as e:
            log(f"CVE error: {e}", "ERROR")
        self._render_cve()
        self._render_summary()

    def _run_ai(self):
        log("\n╔══ AI PHASE ══╗", "AI")
        ai = AIAnalyzer(cb=log)
        ctx = {"osint": self.results.get("osint", {}),
               "nmap": self.results.get("nmap", {}),
               "cve": self.results.get("cve", [])}
        try:
            resp = ai.analyze(ctx)
            self.results["ai"] = resp
            self._render_ai(resp)
        except Exception as e:
            log(f"AI error: {e}", "ERROR")

    # ---------- Renderers ----------
    def _render_osint(self):
        self.osint_txt.delete("1.0", "end")
        d = self.results.get("osint", {})
        if not d: return
        def h(title): self._write(self.osint_txt, f"\n━━━ {title} ━━━\n", Cyber.NEON_CYAN)
        def kv(k, v, color=Cyber.TEXT):
            self._write(self.osint_txt, f"{k:18} ", Cyber.CYAN_DIM)
            self._write(self.osint_txt, f"{v}\n", color)

        h("DNS")
        for k, v in d.get("dns", {}).items():
            if v: kv(k, ", ".join(v[:4]))
        if d.get("whois"):
            h("WHOIS")
            for k, v in d["whois"].items():
                if v: kv(k, v)
        if d.get("technologies"):
            h("TECHNOLOGIES")
            kv("stack", ", ".join(d["technologies"]))
        if d.get("security_headers"):
            h("SECURITY HEADERS")
            kv("score", d["security_headers"]["score"])
            for k, v in d["security_headers"]["present"].items():
                kv(k, v[:80])
            for m in d["security_headers"]["missing"]:
                kv("MISSING", m, Cyber.AMBER)
        if d.get("subdomains"):
            h(f"SUBDOMAINS ({len(d['subdomains'])})")
            for s in d["subdomains"][:40]:
                ip = s.get("ip", "?")
                kv(s["subdomain"], ip, Cyber.MATRIX_GREEN)
        if d.get("reverse_dns"):
            h("REVERSE DNS")
            kv("ip", d["reverse_dns"].get("ip", ""))
            kv("hostname", d["reverse_dns"].get("hostname", ""))
        if d.get("asn"):
            h("ASN")
            kv("as", d["asn"].get("as", ""))
            kv("asname", d["asn"].get("asname", ""))
        if d.get("geoip"):
            h("GEOIP")
            for k, v in d["geoip"].items(): kv(k, v)
        if d.get("ssl_info"):
            h("SSL/TLS")
            for k, v in d["ssl_info"].items(): kv(k, v)
        if d.get("waf", {}).get("detected"):
            h("WAF DETECTED")
            for w in d["waf"]["detected"]:
                kv(w["waf"], w["signature"], Cyber.DANGER)
        if d.get("shodan", {}).get("ports"):
            h("SHODAN")
            kv("ports", d["shodan"]["ports"])
            if d["shodan"].get("vulns"):
                kv("vulns", ", ".join(d["shodan"]["vulns"][:10]), Cyber.DANGER)
        if d.get("wayback", {}).get("interesting"):
            h("WAYBACK INTERESTING")
            for u in d["wayback"]["interesting"][:20]:
                self._write(self.osint_txt, f"  {u}\n", Cyber.AMBER)
        if d.get("github_leaks"):
            h("GITHUB LEAKS")
            for l in d["github_leaks"][:15]:
                kv(l.get("repo", "?"), l.get("file", ""), Cyber.DANGER)

    def _render_nmap(self):
        self.nmap_txt.delete("1.0", "end")
        d = self.results.get("nmap", {})
        hosts = d.get("hosts", [])
        if not hosts:
            self._write(self.nmap_txt, "No nmap data.\n", Cyber.AMBER); return
        for h in hosts:
            self._write(self.nmap_txt, f"\n━━━ HOST: {h['host']}  ({h['state']}) ━━━\n",
                        Cyber.NEON_CYAN)
            for osinfo in h.get("os", []):
                self._write(self.nmap_txt,
                            f"  OS: {osinfo['name']} ({osinfo['accuracy']}%)\n",
                            Cyber.PLASMA)
            for p in h["ports"]:
                svc = f"{p['service']} {p['product']} {p['version']}".strip()
                self._write(self.nmap_txt,
                            f"  ◆ {p['port']:>5}/{p['protocol']}  ", Cyber.NEON_MAGENTA)
                self._write(self.nmap_txt, f"{svc}\n", Cyber.MATRIX_GREEN)
        st = d.get("scan_stats", {})
        if st:
            self._write(self.nmap_txt,
                        f"\nscan completed in {st.get('elapsed_seconds')}s · hosts_up={st.get('hosts_up')}\n",
                        Cyber.CYAN_DIM)

    def _render_cve(self):
        self.cve_txt.delete("1.0", "end")
        cves = self.results.get("cve", [])
        if not cves:
            self._write(self.cve_txt, "No CVE data.\n", Cyber.AMBER); return
        by_sev = {}
        for c in cves:
            s = (c.get("severity") or "UNKNOWN").upper()
            by_sev.setdefault(s, []).append(c)
        self._write(self.cve_txt,
                    f"══════ {len(cves)} CVEs FOUND ══════\n", Cyber.NEON_CYAN)
        for sev, lst in by_sev.items():
            color = {"CRITICAL": Cyber.DANGER, "HIGH": Cyber.AMBER,
                     "MEDIUM": Cyber.AMBER, "LOW": Cyber.MATRIX_GREEN}.get(sev, Cyber.TEXT)
            self._write(self.cve_txt, f"\n▸ {sev} ({len(lst)})\n", color)
            for c in lst[:15]:
                line = (f"  [{c['cve_id']}] CVSS={c.get('cvss_score') or '?'}  "
                        f"port={c.get('port')}  {c.get('description','')[:120]}...\n")
                self._write(self.cve_txt, line, Cyber.TEXT)
                if c.get("exploits"):
                    self._write(self.cve_txt,
                                f"     💥 {len(c['exploits'])} PoC(s)\n", Cyber.NEON_MAGENTA)

    def _render_ai(self, text):
        self.ai_txt.delete("1.0", "end")
        self._write(self.ai_txt, text or "(no response)", Cyber.PLASMA)

    def _render_summary(self):
        self.summary_txt.delete("1.0", "end")
        d_osint = self.results.get("osint", {})
        d_nmap  = self.results.get("nmap", {})
        d_cve   = self.results.get("cve", [])

        def h(t, c=Cyber.NEON_CYAN):
            self._write(self.summary_txt, f"\n▸ {t}\n", c)
        def kv(k, v, c=Cyber.TEXT):
            self._write(self.summary_txt, f"  {k:22} ", Cyber.CYAN_DIM)
            self._write(self.summary_txt, f"{v}\n", c)

        self._write(self.summary_txt, "═══ TARGET SUMMARY ═══\n", Cyber.NEON_MAGENTA)
        kv("target", d_osint.get("target", "-"), Cyber.NEON_CYAN)

        if d_osint:
            h("OSINT")
            kv("subdomains", len(d_osint.get("subdomains", [])), Cyber.MATRIX_GREEN)
            kv("emails", len(d_osint.get("emails", [])))
            kv("tech", len(d_osint.get("technologies", [])))
            kv("sec headers", d_osint.get("security_headers", {}).get("score", "-"))
            kv("waf", d_osint.get("waf", {}).get("count", 0))

        if d_nmap.get("hosts"):
            h("NMAP")
            total_ports = sum(len(hh["ports"]) for hh in d_nmap["hosts"])
            kv("hosts up", len(d_nmap["hosts"]))
            kv("open ports", total_ports, Cyber.MATRIX_GREEN)

        if d_cve:
            h("CVE")
            crit = sum(1 for c in d_cve if (c.get("severity") or "").upper() == "CRITICAL")
            high = sum(1 for c in d_cve if (c.get("severity") or "").upper() == "HIGH")
            kv("total", len(d_cve))
            kv("critical", crit, Cyber.DANGER if crit else Cyber.TEXT)
            kv("high", high, Cyber.AMBER if high else Cyber.TEXT)
            kv("with exploits", sum(1 for c in d_cve if c.get("exploits")),
               Cyber.NEON_MAGENTA)


# ══════════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════════
def main():
    root = tk.Tk()
    app = CyberGUI(root)
    root.mainloop()

if __name__ == "__main__":
    main()
