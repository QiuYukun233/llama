---
name: pqc-readiness
description: Read-only inventory of this machine's cryptography to find what must migrate to post-quantum cryptography (PQC) - OpenSSL, OpenSSH key exchange and keys, TLS server config, certificates, language runtimes, VPNs. Use when the user asks about PQC / post-quantum / quantum-safe migration readiness, "harvest now decrypt later", ML-KEM / ML-DSA support, 后量子加密迁移, or 耐量子計算機暗号(PQC)への移行.
---

# PQC readiness scan

Run the bundled scanner and explain the result. The scanner is read-only and offline.

## Steps

1. Run `python3 scripts/pqc_scan.py --json` (the path is relative to this skill's directory).
   - Add `--path <dir-or-file>` for each place the user says certificates live.
   - Add `--gpg` only if the user wants OpenPGP keys included.
   - Do not use `sudo` unless the user asks. Without root, the sshd result is less exact; say so.
2. Report in the user's language, in this order:
   - **HIGH** - classical-only key exchange / encryption (harvest-now-decrypt-later exposure). Migrate first.
   - **MEDIUM** - classical signatures and identities (certificates, SSH keys). Inventory and plan.
   - **REVIEW** - items the scanner could not judge (VPNs, parse failures). Say who should check.
   - One line for what is already **OK**.
3. For each HIGH item give the concrete next step from the `advice` field and name the owner
   (OS package, application team, CA).

## Rules

- Never change configuration, install packages, or regenerate keys as part of this skill. It is an
  inventory. If the user wants a fix, treat it as a separate, explicitly confirmed task.
- Never open private-key files and never print key material.
- The report contains paths and software versions. Do not send it to external services.
- State the limits: the scan sees this machine only, not remote servers, application source code,
  hardware devices, or data already stored encrypted.
