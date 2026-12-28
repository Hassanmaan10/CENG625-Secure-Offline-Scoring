# Secure Offline Scoring for Robotics Competitions

**CENG625 · Cryptography and Advanced Computer Security**  
Hassan Khalil | Lebanese International University | Fall 2026–2027  
Instructor: Dr. Ibrahim El Bitar

An offline desktop application that lets robotics judges deliver encrypted and digitally signed scorecards to a scoring desk. It implements the Phase 1 proposal: AES-128-GCM, RSA-3072 OAEP, Ed25519, public-key fingerprint verification, and persistent duplicate/conflict prevention.

## 1. Installation

Requirements: Windows or another desktop OS with Python 3.12, SQLite (included with Python), Tcl/Tk (included with a standard Windows Python installation), and the dependencies in `requirements.txt`. Internet is needed for the first dependency installation only. No server, API key, account, or network is required to run the application.

Open the extracted project folder in **VS Code**, then open its terminal.

Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe app.py
```

Alternatively run `powershell -ExecutionPolicy Bypass -File .\setup.ps1` and `powershell -ExecutionPolicy Bypass -File .\run.ps1`. If the Python launcher is not available, replace `py -3.12` with the installed Python 3.12 executable. On macOS/Linux use `python3 -m venv .venv`, then `.venv/bin/python -m pip install -r requirements-dev.txt` and `.venv/bin/python app.py` (install OS Tcl/Tk bindings if missing).

For the existing local development folder, the virtual environment is already installed; run the last command directly. Do not distribute the local `.venv`: create a clean one on another computer.

## 2. Configuration and key exchange

Use a separate local folder for each role and a distinct, strong passphrase for each private key.

1. In the Judge view, generate an Ed25519 key pair; save the encrypted private PEM and public PEM.
2. In the Scoring Desk view, generate an RSA-3072 key pair. Save the encrypted private PEM and public PEM.
3. Exchange **public PEM files only**, and compare their displayed SHA-256 fingerprints in person before using them. Do not copy private PEMs or passphrases to the transfer USB.
4. The desk opens `data/scoring.db` automatically. For an isolated demonstration, launch the app with `.\.venv\Scripts\python.exe app.py --database data/demo.db`. Register the judge's verified public key under a judge ID, then assign the judge to a specific event, team and run.
5. Keep the SQLite database on the trusted desk computer and back it up after the event.

## 3. Live demonstration

Use an empty database and the sample identifiers `MAKEX-DEMO`, `TEAM-01`, `1`, and `JUDGE-A`.

| Step | Action | Expected behavior |
|---|---|---|
| 1 | Assign JUDGE-A to MAKEX-DEMO / TEAM-01 / run 1. | Assignment appears at desk. |
| 2 | Judge creates a signed/encrypted scorecard containing 82 points and saves the JSON package. | Package contains encrypted bytes, not readable score plaintext. |
| 3 | Desk imports card using its encrypted RSA private key and passphrase. | Accepted; total 82. |
| 4 | Rename a copy of the same JSON, restart the app using the same database and import it. | Duplicate; total remains 82. |
| 5 | Create another valid signed card with 92 points for the same event/team/run. | Conflict for review; original 82 retained. |
| 6 | Edit a Base64 character in a copy of the ciphertext or signature, then import. | Rejected; no score changes. |
| 7 | Sign a valid card for an unassigned run. | Rejected because no matching assignment exists. |
| 8 | Enter -1 or 101 points. | Rejected by score validation. |

## 4. Testing

Run the isolated, reproducible demo from the project terminal:

```powershell
.\.venv\Scripts\python.exe demo.py
```

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

The tests use the standard `unittest.TestCase` interface and can run without pytest:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Or use VS Code's **Tasks: Run Task → CENG625: Run tests**. All tests use temporary keys, cards and databases, and do not affect the competition database.

## 5. Design and security

* Each scorecard gets its own random 128-bit AES key and 12-byte nonce. AES-GCM provides confidentiality and a 16-byte authentication tag.
* RSA-OAEP with SHA-256 wraps that AES key to the desk. It never encrypts the whole file.
* Ed25519 signs the canonical envelope. The desk checks the registered judge's signature before attempting decryption.
* After AES-GCM verification, the desk validates the decrypted scorecard and the judge's assignment.
* SQLite constrains the event/team/run identity to a single score, independently of the filename. Identical score imports are duplicates; different scores for the same run are conflicts and cannot silently replace the accepted score.
* Private keys are serialized to passphrase-encrypted PKCS#8 PEM files, not kept in the database.

This is an educational offline prototype, not a certified competition system. Trusted computers, verified public-key fingerprints, strong passphrases, and operational backups are essential. A stolen private key, compromised scoring desk, dishonest judge, or incorrectly scored physical run is outside the protection of the cryptography alone.

## 6. Project layout

```text
app.py            Tkinter interface
demo.py           Reproducible six-check offline demonstration
scoring/          Cryptography and SQLite business logic
tests/            Automated validation suite (unittest / pytest)
requirements.txt  Application dependencies
requirements-dev.txt  Test dependencies
.vscode/          VS Code interpreter, launch and task configurations
setup.ps1         Set up a fresh Windows environment
run.ps1           Start the application
test.ps1          Run validation
```

This source-code repository intentionally excludes generated private keys, scorecards, databases, the virtual environment, and the final report/presentation (submitted separately in Classroom).

## References

1. NIST SP 800-38D, GCM and GMAC: https://csrc.nist.gov/pubs/sp/800/38/d/final
2. NIST SP 800-57 Part 1 Rev. 5, key management: https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final
3. RFC 8017, PKCS #1 v2.2 (RSA-OAEP): https://www.rfc-editor.org/rfc/rfc8017
4. RFC 8032, EdDSA (Ed25519): https://www.rfc-editor.org/rfc/rfc8032
5. PyCA cryptography AES-GCM: https://cryptography.io/en/latest/hazmat/primitives/aead/
6. SQLite CREATE TABLE: https://sqlite.org/lang_createtable.html
