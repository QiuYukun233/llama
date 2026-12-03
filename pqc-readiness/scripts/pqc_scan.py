#!/usr/bin/env python3
"""pqc_scan.py - read-only post-quantum-cryptography (PQC) readiness inventory.

Looks at the machine it runs on and reports which cryptography still relies on
quantum-vulnerable algorithms (RSA, ECDH, ECDSA, EdDSA, DH, DSA) and where a
migration to the NIST standards (ML-KEM / FIPS 203, ML-DSA / FIPS 204,
SLH-DSA / FIPS 205) is already possible.

Guarantees
  * Read-only: writes no files, changes no settings, installs nothing.
  * Offline: opens no network connections.
  * No secrets: never opens files that look like private keys and never prints
    key material - only algorithm names, sizes, dates and paths.
  * Standard library only, Python 3.8+. Linux / macOS / Windows.

Usage
  python3 pqc_scan.py                 # human-readable report
  python3 pqc_scan.py --json          # machine-readable report
  python3 pqc_scan.py --path /srv/tls # also scan extra cert directories/files
  python3 pqc_scan.py --gpg           # also list GnuPG public-key algorithms

Severity
  HIGH    key exchange / encryption that is classical-only. Data captured today
          can be decrypted later ("harvest now, decrypt later"). Migrate first.
  MEDIUM  classical signatures / identities (certificates, SSH keys). Must be
          replaced before a quantum computer exists; inventory and plan.
  REVIEW  something the script found but cannot judge automatically.
  OK      PQC (hybrid) already available or in use.
  INFO    context.
"""
import argparse
import base64
import datetime
import glob
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys

VERSION = "0.1.0"
HOME = os.path.expanduser("~")
FINDINGS = []
MAX_FILE = 1024 * 1024


# ----------------------------------------------------------------- helpers --
def add(sev, area, item, detail, advice=""):
    FINDINGS.append({"severity": sev, "area": area, "item": tidy(item),
                     "detail": tidy(detail), "advice": advice})


def tidy(s):
    """Hide the user name in paths so reports can be shared."""
    return s.replace(HOME, "~") if HOME and HOME != "/" else s


def run(cmd, timeout=15):
    """Run a fixed, read-only command. Returns combined output or None."""
    exe = shutil.which(cmd[0])
    if not exe:
        return None
    try:
        p = subprocess.run([exe] + cmd[1:], stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           timeout=timeout)
        return p.stdout.decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError):
        return None


def looks_private(path):
    n = os.path.basename(path).lower()
    return n.endswith((".key", ".p12", ".pfx", ".jks")) or "priv" in n or \
        re.match(r"(id_[a-z0-9_]+|ssh_host_[a-z0-9]+_key)$", n) is not None


def read(path):
    if looks_private(path):
        return None
    try:
        if os.path.getsize(path) > MAX_FILE:
            return None
        with open(path, "rb") as f:
            return f.read().decode("utf-8", "replace")
    except OSError:
        return None


def ver(text):
    m = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", text or "")
    return tuple(int(x or 0) for x in m.groups()) if m else (0, 0, 0)


def is_pq(name):
    n = name.lower().replace("-", "").replace("_", "")
    return any(k in n for k in ("mlkem", "mldsa", "slhdsa", "sntrup", "kyber",
                                "dilithium", "sphincs", "frodo"))


# ------------------------------------------------------- minimal DER / X.509 --
OIDS = {
    "1.2.840.113549.1.1.1": "RSA", "1.2.840.113549.1.1.10": "RSA-PSS",
    "1.2.840.10045.2.1": "EC", "1.2.840.10040.4.1": "DSA",
    "1.3.101.112": "Ed25519", "1.3.101.113": "Ed448",
    "2.16.840.1.101.3.4.3.17": "ML-DSA-44", "2.16.840.1.101.3.4.3.18": "ML-DSA-65",
    "2.16.840.1.101.3.4.3.19": "ML-DSA-87",
    "2.16.840.1.101.3.4.4.1": "ML-KEM-512", "2.16.840.1.101.3.4.4.2": "ML-KEM-768",
    "2.16.840.1.101.3.4.4.3": "ML-KEM-1024",
    "1.2.840.10045.3.1.7": "P-256", "1.3.132.0.34": "P-384", "1.3.132.0.35": "P-521",
}
for _i in range(20, 32):
    OIDS["2.16.840.1.101.3.4.3.%d" % _i] = "SLH-DSA"


def tlv(b, i):
    """Return (tag, content_start, content_end) of the DER element at i."""
    tag, ln, i = b[i], b[i + 1], i + 2
    if ln & 0x80:
        n = ln & 0x7F
        ln, i = int.from_bytes(b[i:i + n], "big"), i + n
    if i + ln > len(b):
        raise ValueError("truncated DER")
    return tag, i, i + ln


def children(b, s, e):
    out = []
    while s < e:
        tag, cs, ce = tlv(b, s)
        out.append((tag, cs, ce))
        s = ce
    return out


def oid(b):
    parts, v = [b[0] // 40, b[0] % 40], 0
    for c in b[1:]:
        v = (v << 7) | (c & 0x7F)
        if not c & 0x80:
            parts.append(v)
            v = 0
    return ".".join(map(str, parts))


def parse_cert(der):
    """Return dict(alg, bits, not_after, subject) for one DER certificate."""
    _, s, e = tlv(der, 0)
    _, s, e = tlv(der, s)                       # tbsCertificate
    f = children(der, s, e)
    if f[0][0] == 0xA0:                         # explicit version
        f = f[1:]
    validity, subject, spki = f[3], f[4], f[5]
    na = children(der, validity[1], validity[2])[1]
    t = der[na[1]:na[2]].decode("ascii")
    year = int(t[:4]) if na[0] == 0x18 else (2000 + int(t[:2]) if int(t[:2]) < 50 else 1900 + int(t[:2]))
    rest = t[4:] if na[0] == 0x18 else t[2:]
    not_after = "%04d-%s-%s" % (year, rest[0:2], rest[2:4])
    cn = ""
    for _, rs, re_ in children(der, subject[1], subject[2]):
        for _, as_, ae in children(der, rs, re_):
            kv = children(der, as_, ae)
            if oid(der[kv[0][1]:kv[0][2]]) == "2.5.4.3":
                cn = der[kv[1][1]:kv[1][2]].decode("utf-8", "replace")
    algseq, bitstr = children(der, spki[1], spki[2])[:2]
    a = children(der, algseq[1], algseq[2])
    alg_oid = oid(der[a[0][1]:a[0][2]])
    alg = OIDS.get(alg_oid, alg_oid)
    bits = 0
    if alg in ("RSA", "RSA-PSS"):
        _, ks, ke = tlv(der, bitstr[1] + 1)
        mod = children(der, ks, ke)[0]
        bits = int.from_bytes(der[mod[1]:mod[2]], "big").bit_length()
    elif alg == "EC" and len(a) > 1 and a[1][0] == 0x06:
        alg = "ECDSA " + OIDS.get(oid(der[a[1][1]:a[1][2]]), "curve?")
    return {"alg": alg, "bits": bits, "not_after": not_after, "subject": cn}


def certs_in(text):
    for m in re.finditer(r"-----BEGIN CERTIFICATE-----(.+?)-----END CERTIFICATE-----",
                         text, re.S):
        try:
            yield base64.b64decode(re.sub(r"\s+", "", m.group(1)))
        except ValueError:
            continue


def judge_cert(where, c):
    name = "%s (%s)" % (where, c["subject"] or "no CN")
    alg = c["alg"] + (" %d" % c["bits"] if c["bits"] else "")
    detail = "%s, expires %s" % (alg, c["not_after"])
    if is_pq(c["alg"]):
        add("OK", "certificate", name, detail)
    elif c["alg"] == "DSA" or (c["bits"] and c["bits"] < 2048):
        add("HIGH", "certificate", name, detail + " - already weak against classical attacks",
            "Replace now.")
    else:
        long_lived = int(c["not_after"][:4]) >= 2030
        add("MEDIUM", "certificate", name,
            detail + (" - valid into the 2030s" if long_lived else ""),
            "Classical signature key. Record owner and issuing CA; reissue with ML-DSA "
            "(or a hybrid) once your CA and clients support it."
            + (" Long-lived: plan replacement rather than waiting for expiry." if long_lived else ""))


# ------------------------------------------------------------------ checks --
def check_openssl():
    out = run(["openssl", "version"])
    if not out:
        add("INFO", "openssl", "openssl CLI", "not found")
        return
    line = out.strip().splitlines()[0]
    kems = run(["openssl", "list", "-kem-algorithms"]) or ""
    has_kem = "MLKEM" in kems.upper().replace("-", "")
    if line.startswith("OpenSSL") and ver(line) >= (3, 5, 0) or has_kem:
        add("OK", "openssl", line, "ML-KEM / ML-DSA available; TLS 1.3 can use X25519MLKEM768")
    else:
        add("HIGH", "openssl", line,
            "no ML-KEM: everything linked against this library does classical-only TLS key exchange",
            "Move to an OS release / package with OpenSSL 3.5+ (first version with ML-KEM, ML-DSA, SLH-DSA).")
    d = re.search(r'OPENSSLDIR: "(.+?)"', run(["openssl", "version", "-d"]) or "")
    cnf = read(os.path.join(d.group(1), "openssl.cnf")) if d else None
    for m in re.finditer(r"^\s*(Groups|Curves)\s*=\s*(.+)$", cnf or "", re.M | re.I):
        if not is_pq(m.group(2)):
            add("HIGH", "openssl", "openssl.cnf %s = %s" % (m.group(1), m.group(2).strip()),
                "TLS groups are pinned to classical curves",
                "Add X25519MLKEM768 at the front of the list (needs OpenSSL 3.5+).")


SSH_TYPES = re.compile(r"(?:^|\s)((?:sk-)?(?:ssh-(?:rsa|dss|ed25519|mldsa\S*)|ecdsa-sha2-\S+)\S*)\s+([A-Za-z0-9+/=]+)")


def ssh_key_info(line):
    m = SSH_TYPES.search(line)
    if not m:
        return None
    typ, bits = m.group(1), 0
    if typ == "ssh-rsa":
        try:
            blob, i, parts = base64.b64decode(m.group(2)), 0, []
            while i < len(blob):
                n = int.from_bytes(blob[i:i + 4], "big")
                parts.append(blob[i + 4:i + 4 + n])
                i += 4 + n
            bits = int.from_bytes(parts[2], "big").bit_length()
        except (ValueError, IndexError):
            pass
    return typ, bits


def judge_ssh_key(where, typ, bits, pq_sig):
    detail = typ + (" %d bit" % bits if bits else "")
    if is_pq(typ):
        add("OK", "ssh-key", where, detail)
    elif typ == "ssh-dss" or (bits and bits < 2048):
        add("HIGH", "ssh-key", where, detail + " - already weak against classical attacks",
            "Replace now (ed25519 today; a PQ type when available).")
    else:
        add("MEDIUM", "ssh-key", where, detail + " - classical signature key",
            "This OpenSSH offers a post-quantum key type: plan re-keying." if pq_sig else
            "This OpenSSH has no post-quantum key type yet. Keep in the inventory; "
            "the key exchange (above) is the urgent part.")


def kex_verdict(side, label, kex):
    """kex: effective ordered KexAlgorithms list."""
    pq = [k for k in kex if is_pq(k)]
    if not pq:
        add("HIGH", side, label, "no post-quantum key exchange enabled: " + ",".join(kex[:4]),
            "Remove the KexAlgorithms override or add mlkem768x25519-sha256 "
            "(sntrup761x25519-sha512 on OpenSSH 9.0-9.8) at the front.")
    elif not is_pq(kex[0]):
        add("HIGH", side, label, "PQ key exchange enabled but not preferred (first is %s)" % kex[0],
            "Put %s first in KexAlgorithms." % pq[0])
    else:
        note = "" if any("mlkem" in k for k in pq) else \
            " (NTRU Prime hybrid only; the NIST-standard ML-KEM hybrid needs OpenSSH 9.9+)"
        add("OK", side, label, "prefers " + kex[0] + note)


def check_ssh():
    v = run(["ssh", "-V"])
    if not v:
        add("INFO", "ssh-client", "OpenSSH", "not found")
        return
    v = v.strip().splitlines()[0]
    supported = (run(["ssh", "-Q", "kex"]) or "").split()
    pq_sig = any(is_pq(k) for k in (run(["ssh", "-Q", "key"]) or "").split())
    if not any(is_pq(k) for k in supported):
        add("HIGH", "ssh-client", v, "this OpenSSH build has no post-quantum key exchange",
            "Upgrade to OpenSSH 9.9+ (ML-KEM hybrid; 9.0+ already has the sntrup761 hybrid).")
    else:
        g = re.search(r"^kexalgorithms\s+(\S+)", run(["ssh", "-G", "localhost"]) or "", re.M | re.I)
        kex_verdict("ssh-client", v + " client defaults", g.group(1).split(",") if g else supported)

    # server side
    sshd = shutil.which("sshd") or next((p for p in ("/usr/sbin/sshd", "/usr/local/sbin/sshd")
                                         if os.path.exists(p)), None)
    cfgs = ["/etc/ssh/sshd_config"] + sorted(glob.glob("/etc/ssh/sshd_config.d/*.conf"))
    if sshd or os.path.exists(cfgs[0]):
        t = re.search(r"^kexalgorithms\s+(\S+)", run([sshd, "-T"]) or "", re.M | re.I) if sshd else None
        if t:
            kex_verdict("ssh-server", "sshd effective config", t.group(1).split(","))
        else:
            over = None
            for c in cfgs:
                for m in re.finditer(r"^\s*KexAlgorithms\s+(\S+)", read(c) or "", re.M | re.I):
                    over = over or (c, m.group(1))
            if not over or over[1][0] in "+^":
                add("INFO", "ssh-server", "sshd", "KexAlgorithms not overridden: server uses the "
                    "defaults of its OpenSSH version (see ssh-client result; run as root for the exact list)")
            elif over[1][0] == "-":
                add("REVIEW", "ssh-server", over[0], "KexAlgorithms removes entries: " + over[1],
                    "Make sure no mlkem/sntrup algorithm is removed.")
            else:
                kex_verdict("ssh-server", over[0], over[1].split(","))

    for p in sorted(glob.glob("/etc/ssh/ssh_host_*_key.pub")) + \
            sorted(glob.glob(os.path.join(HOME, ".ssh", "*.pub"))):
        k = ssh_key_info(read(p) or "")
        if k:
            judge_ssh_key(p, k[0], k[1], pq_sig)
    ak = read(os.path.join(HOME, ".ssh", "authorized_keys"))
    if ak:
        counts = {}
        for line in ak.splitlines():
            k = None if line.lstrip().startswith("#") else ssh_key_info(line)
            if k:
                label = k[0] + (" %d" % k[1] if k[1] else "")
                counts[label] = counts.get(label, 0) + 1
        if counts:
            add("INFO" if all(is_pq(c) for c in counts) else "MEDIUM", "ssh-key",
                "~/.ssh/authorized_keys", ", ".join("%d x %s" % (n, t) for t, n in sorted(counts.items())),
                "Classical login keys: re-key together with the owners' key pairs.")


WEB_DIRS = ["/etc/nginx", "/etc/apache2", "/etc/httpd", "/usr/local/etc/nginx", "/opt/homebrew/etc/nginx"]


def check_web():
    cert_paths = set()
    for root in WEB_DIRS:
        for dp, _, files in os.walk(root):
            for fn in files:
                p = os.path.join(dp, fn)
                if not (fn.endswith(".conf") or "sites-enabled" in dp):
                    continue
                txt = re.sub(r"#.*", "", read(p) or "")
                for m in re.finditer(r"(?:ssl_certificate|SSLCertificateFile)\s+\"?([^\s;\"]+)", txt):
                    cert_paths.add(m.group(1))
                for m in re.finditer(r"^\s*(ssl_protocols|SSLProtocol)\s+([^;\n]+)", txt, re.M | re.I):
                    val = m.group(2).strip()
                    lst = val.lower().split()
                    if m.group(1).lower() == "ssl_protocols":
                        no13 = "tlsv1.3" not in lst
                    else:  # Apache: only an explicit positive list without 1.3 excludes it
                        no13 = not any(t.lstrip("+") in ("all", "tlsv1.3") for t in lst)
                    if no13:
                        add("HIGH", "tls-server", p, "%s %s - TLS 1.3 is not enabled" % (m.group(1), val),
                            "Post-quantum key exchange exists only in TLS 1.3. Enable TLSv1.3.")
                for m in re.finditer(r"^\s*(ssl_ecdh_curve|SSLOpenSSLConfCmd\s+(?:Curves|Groups)|"
                                     r"ssl_conf_command\s+(?:Curves|Groups))\s+([^;\n]+)", txt, re.M | re.I):
                    if is_pq(m.group(2)):
                        add("OK", "tls-server", p, "%s %s" % (m.group(1), m.group(2).strip()))
                    elif m.group(2).strip().lower() != "auto":
                        add("HIGH", "tls-server", p,
                            "%s %s - key exchange pinned to classical curves" % (m.group(1), m.group(2).strip()),
                            "Add X25519MLKEM768 first (needs OpenSSL 3.5+), or drop the directive to use library defaults.")
    return cert_paths


def check_certs(extra):
    files = set(extra)
    files.update(glob.glob("/etc/letsencrypt/live/*/cert.pem"))
    for d in ("/etc/pki/tls/certs", "/etc/ssl/local"):
        files.update(glob.glob(os.path.join(d, "*")))
    seen = 0
    for p in sorted(files):
        if os.path.isdir(p):
            sub = [os.path.join(dp, f) for dp, _, fs in os.walk(p) for f in fs]
        else:
            sub = [p]
        for f in sub:
            if not f.lower().endswith((".pem", ".crt", ".cer", ".cert")):
                continue
            ders = list(certs_in(read(f) or ""))
            if not ders or len(ders) > 8:        # > 8 certs = CA bundle / trust store
                continue
            try:
                judge_cert(f, parse_cert(ders[0]))
                seen += 1
            except (ValueError, IndexError, UnicodeDecodeError):
                add("REVIEW", "certificate", f, "could not parse certificate")
    if not seen:
        add("INFO", "certificate", "server certificates",
            "none found in the default locations (use --path DIR to point at yours)")


def check_policy_and_vpn():
    pol = read("/etc/crypto-policies/config")
    if pol:
        add("INFO", "os-policy", "system crypto policy", pol.strip(),
            "RHEL family: this policy sets TLS/SSH algorithms system-wide; check that it allows the PQ hybrids.")
    for label, pat in (("WireGuard", "/etc/wireguard"), ("IPsec (strongSwan/Libreswan)", "/etc/ipsec.conf"),
                       ("IPsec (swanctl)", "/etc/swanctl"), ("OpenVPN", "/etc/openvpn")):
        if os.path.exists(pat):
            add("REVIEW", "vpn", label, "configuration present at " + pat + " (not opened: may hold private keys)",
                "VPN tunnels are a prime harvest-now-decrypt-later target. Check with the owner whether a "
                "PQ/hybrid key exchange (or, for WireGuard, a pre-shared key) is in use.")


def check_runtimes():
    import ssl
    v = ssl.OPENSSL_VERSION
    add("OK" if v.startswith("OpenSSL") and ver(v) >= (3, 5, 0) else "MEDIUM", "runtime",
        "Python %s" % platform.python_version(), "ssl module linked with " + v,
        "" if ver(v) >= (3, 5, 0) else "Python TLS clients on this interpreter cannot negotiate ML-KEM; "
        "follows the OpenSSL upgrade.")
    out = run(["java", "-version"])
    if out:
        m = re.search(r'version "([^"]+)"', out)
        jv = m.group(1) if m else out.splitlines()[0]
        major = ver(jv)[1] if jv.startswith("1.") else ver(jv + ".0")[0]
        if major >= 27:
            add("OK", "runtime", "Java " + jv, "ML-KEM/ML-DSA APIs and hybrid TLS 1.3 key exchange available")
        elif major >= 24:
            add("MEDIUM", "runtime", "Java " + jv, "ML-KEM/ML-DSA APIs present, but JSSE has no hybrid TLS key exchange",
                "Confirm against the JDK release notes (JEP 527); plan the JDK upgrade or a PQ-capable provider.")
        else:
            add("HIGH", "runtime", "Java " + jv, "no PQC in the JDK: Java TLS is classical-only",
                "Plan a JDK upgrade (PQ algorithms from JDK 24) or add a provider such as Bouncy Castle.")
    out = run(["go", "version"])
    if out:
        gv = ver(out)
        add("OK" if gv >= (1, 24, 0) else "HIGH", "runtime", out.strip(),
            "crypto/tls enables X25519MLKEM768 by default" if gv >= (1, 24, 0)
            else "crypto/tls has no standard ML-KEM hybrid",
            "" if gv >= (1, 24, 0) else "Rebuild services with Go 1.24+.")
    out = run(["node", "-p", "process.version+' / OpenSSL '+process.versions.openssl"])
    if out:
        ov = ver(out.split("OpenSSL")[-1])
        add("OK" if ov >= (3, 5, 0) else "HIGH", "runtime", "Node.js " + out.strip(),
            "bundled OpenSSL %s ML-KEM" % ("supports" if ov >= (3, 5, 0) else "lacks"),
            "" if ov >= (3, 5, 0) else "Move to a Node.js line that bundles OpenSSL 3.5+.")


def check_gpg():
    if not os.path.isdir(os.path.join(HOME, ".gnupg")):
        return
    out = run(["gpg", "--batch", "--no-auto-check-trustdb", "--list-keys", "--with-colons"]) or ""
    names = {"1": "RSA", "16": "ElGamal", "17": "DSA", "18": "ECDH", "19": "ECDSA", "22": "EdDSA", "8": "Kyber/ML-KEM"}
    counts = {}
    for line in out.splitlines():
        f = line.split(":")
        if f[0] in ("pub", "sub") and len(f) > 3:
            label = "%s %s" % (names.get(f[3], "algo " + f[3]), f[2])
            counts[label] = counts.get(label, 0) + 1
    if counts:
        add("MEDIUM", "openpgp", "GnuPG public keyring",
            ", ".join("%d x %s" % (n, t) for t, n in sorted(counts.items())),
            "RSA/ECDH encryption subkeys are harvest-now-decrypt-later exposed; "
            "follow GnuPG/OpenPGP PQC support for your version.")


def check_os():
    sysname = platform.system()
    desc = "%s %s (%s)" % (sysname, platform.release(), platform.machine())
    if sysname == "Linux":
        m = re.search(r'^PRETTY_NAME="?([^"\n]+)', read("/etc/os-release") or "", re.M)
        desc = (m.group(1) if m else desc) + ", kernel " + platform.release()
    elif sysname == "Darwin":
        desc = "macOS " + platform.mac_ver()[0]
    elif sysname == "Windows":
        desc = "Windows " + platform.version()
        ps = ["powershell", "-NoProfile", "-NonInteractive", "-Command"]
        out = run(ps + ["Get-ChildItem Cert:\\LocalMachine\\My,Cert:\\CurrentUser\\My | ForEach-Object "
                        "{ '{0}|{1}|{2}' -f $_.Subject,$_.PublicKey.Oid.Value,$_.NotAfter.ToString('yyyy-MM-dd') }"], 40)
        for line in (out or "").splitlines():
            f = line.strip().rsplit("|", 2)
            if len(f) == 3 and re.match(r"[\d.]+$", f[1]):
                alg = OIDS.get(f[1], f[1])
                judge_cert("Windows cert store", {"alg": "ECDSA" if alg == "EC" else alg, "bits": 0,
                                                  "not_after": f[2], "subject": f[0][:60]})
        curves = run(ps + ["Get-TlsEccCurve"], 40)
        if curves:
            if is_pq(curves):
                add("OK", "tls-schannel", "Schannel", "ML-KEM group present in the TLS curve list")
            else:
                add("REVIEW", "tls-schannel", "Schannel", "no ML-KEM group in Get-TlsEccCurve output",
                    "Check Microsoft's PQC documentation for this Windows build; PQC needs Windows 11 24H2 / "
                    "Server 2025 or later with current updates.")
    add("INFO", "system", desc, "scanned by pqc_scan %s as %s" %
        (VERSION, "an unprivileged user" if not hasattr(os, "geteuid") or os.geteuid() else "root"))


# -------------------------------------------------------------------- main --
ORDER = ["HIGH", "MEDIUM", "REVIEW", "OK", "INFO"]


def main():
    ap = argparse.ArgumentParser(description="Read-only PQC migration readiness scan of this machine.")
    ap.add_argument("--json", action="store_true", help="print JSON instead of text")
    ap.add_argument("--path", action="append", default=[], metavar="P",
                    help="extra certificate file or directory to inspect (repeatable)")
    ap.add_argument("--gpg", action="store_true", help="also list GnuPG public-key algorithms")
    ap.add_argument("--show-host", action="store_true", help="include the host name in the report")
    args = ap.parse_args()

    for step in (check_os, check_openssl, check_ssh, check_policy_and_vpn, check_runtimes):
        try:
            step()
        except Exception as e:  # one broken check must not hide the others
            add("REVIEW", "scanner", step.__name__, "check failed: %r" % e)
    try:
        check_certs(list(args.path) + sorted(check_web()))
        if args.gpg:
            check_gpg()
    except Exception as e:
        add("REVIEW", "scanner", "certificates", "check failed: %r" % e)

    FINDINGS.sort(key=lambda f: (ORDER.index(f["severity"]), f["area"], f["item"]))
    summary = {s: sum(1 for f in FINDINGS if f["severity"] == s) for s in ORDER}
    meta = {"tool": "pqc_scan", "version": VERSION, "date": datetime.date.today().isoformat(),
            "host": socket.gethostname() if args.show_host else "(hidden)"}
    if args.json:
        json.dump({"meta": meta, "summary": summary, "findings": FINDINGS}, sys.stdout,
                  indent=2, ensure_ascii=False)
        print()
        return
    print("PQC readiness scan  %s  host=%s  (read-only, offline)" % (meta["date"], meta["host"]))
    print("=" * 78)
    for f in FINDINGS:
        print("[%-6s] %-12s %s" % (f["severity"], f["area"], f["item"]))
        print("         %s" % f["detail"])
        if f["advice"] and f["severity"] in ("HIGH", "MEDIUM", "REVIEW"):
            print("         -> %s" % f["advice"])
    print("=" * 78)
    print("  ".join("%s %d" % (s, summary[s]) for s in ORDER))
    print("HIGH = classical-only key exchange (migrate first)   "
          "MEDIUM = classical signatures (inventory, plan)")


if __name__ == "__main__":
    main()
