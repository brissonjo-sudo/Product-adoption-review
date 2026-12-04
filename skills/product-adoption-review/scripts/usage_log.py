"""Local, privacy-minimizing usage log for product-adoption-review."""

from __future__ import annotations

import argparse
import errno
import hashlib
import io
import json
import os
import re
import sys
import tempfile
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, BinaryIO

SCHEMA_VERSION = 2
DEFAULT_THRESHOLD = 10
LOCK_NAME = ".journal.lock"
MAX_FINDINGS = 4
SEVERITIES = {"info", "minor", "major", "blocker"}
EVIDENCE_STATUSES = {"observed", "declared", "unverified", "contradictory"}
VERSION_SCOPES = {"current", "earlier", "unspecified", "not-applicable"}
TARGET_STAGES = {"assisted-pilot", "closed-beta", "public-beta", "stable-release"}
CATEGORIES = {
    "audience",
    "promise",
    "demo",
    "identity",
    "install",
    "compatibility",
    "discovery",
    "distribution",
    "measurement",
    "evidence",
}
ARTIFACT_KINDS = {
    "repository",
    "plugin",
    "application",
    "document",
    "release",
    "other",
}
SENSITIVE_PATTERNS = (
    re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/]"),  # lecteur Windows, pas « https:/ »
    re.compile(r"\\\\[\w.-]+[\\/]"),  # chemin UNC
    re.compile(r"~[\\/]"),
    re.compile(r"(?:^|[\s(\"'=])/[\w.-]+/"),  # chemin absolu Unix
    re.compile(r"/(?:Users|home)/", re.IGNORECASE),
    re.compile(r"\b(?:sk|ghp|github_pat)_[A-Za-z0-9_-]{8,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{16,}"),
    re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{8,}"),  # jeton Slack
    re.compile(r"\beyJ[\w-]{8,}\.[\w-]{8,}\."),  # JWT
    re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),  # clé Google
    re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),
    re.compile(r"\b(?:password|passwd|token|secret|api[_-]?key)\s*[:=]", re.IGNORECASE),
    re.compile(r"\b(?:jeton|mot de passe|cl[ée] (?:d['’]api|api))\s*[:=]", re.IGNORECASE),
    re.compile(r"https?://\S+\?\S+"),
    # Une adresse d'hébergeur de code avec chemin nomme un compte ou un projet.
    re.compile(
        r"(?<![\w.-])(?:www\.|gist\.)?(?:github\.com|gitlab\.com|bitbucket\.org)/[\w.-]+",
        re.IGNORECASE,
    ),
    # Téléphone français (0X XX XX XX XX) ou international (+indicatif) ; pas les dates ni montants.
    re.compile(r"(?<![\w.+-])(?:0[1-9](?:[ .-]?\d{2}){4}|\+\d{1,3}(?:[ .-]?\d){7,})(?!\d)"),
    re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}(?: ?[A-Z0-9]{1,3})?\b"),  # IBAN
)
ISSUE_ID_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
KNOWN_ISSUE_IDS = {
    "release-evidence-mismatch": "La preuve ne porte pas sur la version distribuée",
    "release-version-mismatch": "Le numéro du paquet diverge de celui de son contenu",
    "installation-lifecycle-incomplete": (
        "Acquisition, vérification, mise à jour ou retrait manquent"
    ),
    "artifact-unavailable": "L'artefact demandé ne peut pas être obtenu",
    "claim-evidence-mismatch": "Une affirmation actuelle dépasse ou contredit la preuve",
    "adoption-feedback-missing": "Aucun retour volontaire n'est organisé",
    "demo-missing": "Aucune démonstration avant/après ou entrée/sortie du résultat promis",
    "personal-data-in-public-repo": (
        "Donnée personnelle ou secret dans les fichiers ou l'historique publiés"
    ),
    "install-prerequisite-unverified": (
        "Un prérequis d'installation n'est pas déclaré ou pas vérifié"
    ),
    "docs-out-of-sync": "La documentation ne correspond plus à l'état diffusé",
    "distribution-status-ambiguity": "Le statut de diffusion (privé, pilote, public) est ambigu",
}


def state_dir() -> Path:
    override = os.environ.get("PRODUCT_ADOPTION_REVIEW_STATE_DIR")
    if override:
        return Path(override)
    # Hors AppData : l'application Codex du Microsoft Store y virtualise les écritures.
    base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / "product-adoption-review"


DISABLE_LOG_ENV = "PRODUCT_ADOPTION_REVIEW_DISABLE_LOG"


def log_enabled() -> bool:
    """Le journal est actif sauf si l'utilisateur l'a explicitement coupé."""
    value = os.environ.get(DISABLE_LOG_ENV, "").strip().casefold()
    return value not in {"1", "true", "yes", "oui"}


def legacy_state_dirs() -> list[Path]:
    """Emplacements Windows antérieurs à la 0.3.0, y compris la copie virtualisée du Store."""
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        return []
    base = Path(local)
    suffix = Path("Codex") / "product-adoption-review"
    stores = sorted(base.glob("Packages/OpenAI.Codex_*/LocalCache/Local"))
    return [base / suffix, *(store / suffix for store in stores)]


def _unmigrated_legacy(root: Path, current: list[dict[str, Any]]) -> dict[str, Any]:
    known = {item.get("usage_id") for item in current}
    for legacy in legacy_state_dirs():
        if legacy == root or not (legacy / "usage.jsonl").exists():
            continue
        missing = [
            item for item in read_jsonl(legacy / "usage.jsonl") if item.get("usage_id") not in known
        ]
        if missing:
            return {
                "legacy_state_dir": str(legacy),
                "legacy_unmigrated_events": len(missing),
                "migration_hint": f"copier le contenu de legacy_state_dir vers {root}",
            }
    return {}


def _safe_text(value: str, field: str) -> str:
    text = value.strip()
    if not text or len(text) > 500:
        raise ValueError(f"{field}: texte vide ou supérieur à 500 caractères")
    for pattern in SENSITIVE_PATTERNS:
        if pattern.search(text):
            raise ValueError(f"{field}: contenu potentiellement sensible refusé")
    return text


def _install_id(root: Path) -> str:
    """Lire ou publier un identifiant complet, sous le verrou du journal."""
    path = root / "install-id"
    try:
        existing = path.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        existing = ""
    if existing:
        return existing

    value = str(uuid.uuid4())
    fd, name = tempfile.mkstemp(prefix=".install-id.", suffix=".tmp", dir=root)
    temporary = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(value + "\n")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    return value


def _check_project_root(project_root: str) -> None:
    # Path.resolve() refuse le caractère nul sous Linux mais pas sous Windows.
    if not project_root.strip() or "\x00" in project_root:
        raise ValueError("project_root: chemin vide ou invalide")


def _project_id_locked(project_root: str, root: Path) -> str:
    _check_project_root(project_root)
    normalized = str(Path(project_root).resolve()).casefold()
    digest = hashlib.sha256(f"{_install_id(root)}\0{normalized}".encode()).hexdigest()
    return digest[:16]


def project_id(project_root: str, root: Path) -> str:
    with _lock(root):
        return _project_id_locked(project_root, root)


def known_project_id(event: dict[str, Any]) -> str | None:
    value = event.get("project_id")
    if isinstance(value, str) and value.strip() and value.strip().casefold() != "unknown":
        return value.strip()
    return None


if sys.platform == "win32":
    import msvcrt

    def _acquire_lock(fd: int) -> None:
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)

    def _release_lock(fd: int) -> None:
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)

else:
    import fcntl

    def _acquire_lock(fd: int) -> None:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def _release_lock(fd: int) -> None:
        fcntl.flock(fd, fcntl.LOCK_UN)


@contextmanager
def _lock(root: Path, timeout: float = 5.0) -> Iterator[None]:
    # Ne jamais supprimer ce fichier : tous les processus doivent verrouiller le même
    # objet. Le système libère le verrou à la fermeture ou à la mort du propriétaire.
    fd = os.open(root / LOCK_NAME, os.O_CREAT | os.O_RDWR, 0o600)
    deadline = time.monotonic() + timeout
    try:
        while True:
            try:
                _acquire_lock(fd)
                break
            except OSError as exc:
                if exc.errno not in {errno.EACCES, errno.EAGAIN, errno.EDEADLK}:
                    raise
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError(
                        f"journal verrouillé depuis plus de {timeout:g} secondes ; "
                        "réessayer après la fin de l'autre opération"
                    ) from exc
                time.sleep(min(0.05, remaining))
        try:
            yield
        finally:
            _release_lock(fd)
    finally:
        os.close(fd)


def _drop_incomplete_tail(handle: BinaryIO) -> None:
    """Retire la dernière ligne laissée incomplète par une écriture interrompue."""
    handle.seek(0, os.SEEK_END)
    if handle.tell() == 0:
        return
    handle.seek(-1, os.SEEK_END)
    if handle.read(1) == b"\n":
        return
    handle.seek(0)
    data = handle.read()
    cut = data.rfind(b"\n") + 1
    try:
        json.loads(data[cut:])
    except ValueError:
        handle.truncate(cut)
    else:
        handle.write(b"\n")  # ligne valide sans fin de ligne : la conserver


def append_jsonl(path: Path, item: dict[str, Any]) -> None:
    payload = json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n"
    with path.open("a+b") as handle:
        _drop_incomplete_tail(handle)
        handle.write(payload.encode("utf-8"))
        handle.flush()
        os.fsync(handle.fileno())


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    items: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, line in enumerate(lines):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            if index == len(lines) - 1:
                break
            raise ValueError(f"JSONL invalide à la ligne {index + 1}: {path}") from None
        identity = str(item.get("usage_id") or item.get("review_id") or "")
        if identity and identity in seen:
            continue
        if identity:
            seen.add(identity)
        items.append(item)
    return items


def _issue_id(value: str) -> str:
    issue_id = _safe_text(value, "finding.issue_id")
    if not ISSUE_ID_PATTERN.fullmatch(issue_id):
        raise ValueError("finding.issue_id: utiliser un identifiant kebab-case stable")
    return issue_id


def parse_finding(value: str) -> dict[str, Any]:
    # L'ancien format à 3 champs reste lisible dans le journal (review_usage), plus enregistrable.
    parts = value.split("|", 6)
    if len(parts) != 7:
        raise ValueError(
            "finding attendu: issue-id|categorie|severite|preuve|version|reproductible|resume"
        )
    (
        raw_issue_id,
        category,
        severity,
        evidence_status,
        version_scope,
        reproducible_text,
        summary,
    ) = parts
    issue_id = _issue_id(raw_issue_id)
    safe_summary = _safe_text(summary, "finding.summary")
    if reproducible_text not in {"true", "false"}:
        raise ValueError("finding.reproducible attendu: true ou false")
    reproducible = reproducible_text == "true"
    if category not in CATEGORIES:
        raise ValueError(f"catégorie inconnue: {category}")
    if severity not in SEVERITIES:
        raise ValueError(f"sévérité inconnue: {severity}")
    if evidence_status not in EVIDENCE_STATUSES:
        raise ValueError(f"état de preuve inconnu: {evidence_status}")
    if version_scope not in VERSION_SCOPES:
        raise ValueError(f"portée de version inconnue: {version_scope}")
    return {
        "issue_id": issue_id,
        "category": _safe_text(category, "finding.category"),
        "severity": severity,
        "evidence_status": evidence_status,
        "version_scope": version_scope,
        "reproducible": reproducible,
        "summary": safe_summary,
    }


def parse_improvement(value: str) -> dict[str, str]:
    parts = value.split("|", 2)
    if len(parts) != 3:
        raise ValueError("improvement attendu: issue-id|changement-minimal|test")
    issue_id, change, test = parts
    return {
        "issue_id": _issue_id(issue_id),
        "minimal_change": _safe_text(change, "improvement.minimal_change"),
        "regression_test": _safe_text(test, "improvement.regression_test"),
    }


def record(args: argparse.Namespace) -> dict[str, Any]:
    root = state_dir()
    if args.artifact_kind not in ARTIFACT_KINDS:
        raise ValueError(f"type de livrable inconnu: {args.artifact_kind}")
    if len(args.finding) > MAX_FINDINGS:
        raise ValueError(f"au plus {MAX_FINDINGS} constats décisifs par audit")
    findings = [parse_finding(value) for value in args.finding]
    improvements = [parse_improvement(value) for value in getattr(args, "improvement", [])]
    if len({finding["issue_id"] for finding in findings}) != len(findings):
        raise ValueError("un problème ne peut apparaître qu'une fois par audit")
    if len({item["issue_id"] for item in improvements}) != len(improvements):
        raise ValueError("une proposition ne peut apparaître qu'une fois par problème")
    finding_ids = {finding["issue_id"] for finding in findings}
    improvement_ids = {improvement["issue_id"] for improvement in improvements}
    if improvement_ids - finding_ids:
        raise ValueError("improvement: identifiant absent des constats")
    if finding_ids - improvement_ids:
        raise ValueError("chaque constat doit avoir un changement minimal et un test")
    target_stage = getattr(args, "target_stage", None)
    if target_stage not in TARGET_STAGES:
        raise ValueError(f"niveau de diffusion inconnu: {target_stage}")
    event = {
        "schema_version": SCHEMA_VERSION,
        "usage_id": str(uuid.uuid4()),
        "occurred_at": datetime.now(timezone.utc).isoformat(),
        "artifact_kind": args.artifact_kind,
        "trigger": _safe_text(args.trigger, "trigger"),
        "audience": _safe_text(args.audience, "audience"),
        "channel": _safe_text(args.channel, "channel"),
        "target_stage": target_stage,
        "findings": findings,
        "improvements": improvements,
        "decisions": [_safe_text(value, "decision") for value in args.decision],
        "verification": [_safe_text(value, "verification") for value in args.verification],
        "outcome": _safe_text(args.outcome, "outcome"),
        "completed": bool(args.completed),
    }
    _check_project_root(args.project_root)  # journal actif ou non
    if not log_enabled():
        # Contrat validé, rien n'est écrit : ni journal, ni dossier d'état, ni identifiant.
        return {**event, "recorded": False, "log_enabled": False, "new_issue_ids": []}
    root.mkdir(parents=True, exist_ok=True)
    with _lock(root):
        event["project_id"] = _project_id_locked(args.project_root, root)
        seen = _journal_issue_ids(read_jsonl(root / "usage.jsonl"))
        append_jsonl(root / "usage.jsonl", event)
    new_ids = sorted(finding_ids - KNOWN_ISSUE_IDS.keys() - seen.keys())
    return {**event, "recorded": True, "log_enabled": True, "new_issue_ids": new_ids}


def _journal_issue_ids(events: list[dict[str, Any]]) -> dict[str, dict[str, set[str]]]:
    """Identifiants explicites du journal : usages et projets où chacun apparaît."""
    found: dict[str, dict[str, set[str]]] = {}
    for event in events:
        for finding in event.get("findings", []):
            issue_id = finding.get("issue_id")
            if issue_id:
                entry = found.setdefault(issue_id, {"uses": set(), "projects": set()})
                entry["uses"].add(str(event.get("usage_id")))
                project = known_project_id(event)
                if project is not None:
                    entry["projects"].add(project)
    return found


def issues() -> dict[str, Any]:
    found = _journal_issue_ids(read_jsonl(state_dir() / "usage.jsonl"))
    rows: list[dict[str, Any]] = [
        {
            "issue_id": issue_id,
            "known": issue_id in KNOWN_ISSUE_IDS,
            "description": KNOWN_ISSUE_IDS.get(issue_id, ""),
            "occurrences": len(found.get(issue_id, {}).get("uses", ())),
            "projects": len(found.get(issue_id, {}).get("projects", ())),
        }
        for issue_id in sorted(KNOWN_ISSUE_IDS.keys() | found.keys())
    ]
    rows.sort(key=lambda row: (not row["known"], -row["occurrences"], row["issue_id"]))
    return {"issues": rows}


def status(threshold: int = DEFAULT_THRESHOLD) -> dict[str, Any]:
    if threshold < 1:
        raise ValueError("threshold doit être positif")
    root = state_dir()
    events = read_jsonl(root / "usage.jsonl")
    usage = [item for item in events if item.get("completed") is True]
    reviews = read_jsonl(root / "review-events.jsonl")
    reported = max((int(item.get("end_count", 0)) for item in reviews), default=0)
    pending = max(0, len(usage) - reported)
    latest: dict[str, str] = {}
    for item in reviews:  # la dernière décision sur un bilan l'emporte
        if item.get("batch_id"):
            latest[str(item["batch_id"])] = str(item.get("status", "proposed"))
    return {
        "state_dir": str(root),
        "log_enabled": log_enabled(),
        "total_completed": len(usage),
        "reported_completed": reported,
        "pending_completed": pending,
        "threshold": threshold,
        "review_due": pending >= threshold,
        "next_review_at": reported + threshold,
        "accepted_reviews": sorted(key for key, value in latest.items() if value == "accepted"),
        "undecided_reviews": sorted(key for key, value in latest.items() if value == "proposed"),
        **_unmigrated_legacy(root, events),
    }


REQUIRED_RECORD_FIELDS = (
    "project_root",
    "artifact_kind",
    "trigger",
    "audience",
    "channel",
    "target_stage",
    "outcome",
)
LIST_RECORD_FIELDS = ("finding", "improvement", "decision", "verification")


def args_from_file(path: str) -> argparse.Namespace:
    """Lit les arguments de record depuis un JSON, pour éviter une ligne de commande longue."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("--input : objet JSON attendu")
    unknown = set(data) - {*REQUIRED_RECORD_FIELDS, *LIST_RECORD_FIELDS, "completed"}
    if unknown:
        raise ValueError(f"--input : champs inconnus {sorted(unknown)}")
    missing = [key for key in REQUIRED_RECORD_FIELDS if not isinstance(data.get(key), str)]
    if missing:
        raise ValueError(f"--input : champs texte obligatoires manquants {missing}")
    for key in LIST_RECORD_FIELDS:
        values = data.setdefault(key, [])
        if not isinstance(values, list) or not all(isinstance(item, str) for item in values):
            raise ValueError(f"--input : {key} doit être une liste de textes")
    if not isinstance(data.setdefault("completed", False), bool):
        raise ValueError("--input : completed doit valoir true ou false")
    return argparse.Namespace(**data)


def finish(
    input_path: str, threshold: int = DEFAULT_THRESHOLD, remove_input: bool = False
) -> dict[str, Any]:
    """Enregistre l'audit, génère le bilan s'il est dû et renvoie l'état, en un appel."""
    if threshold < 1:
        raise ValueError("threshold doit être positif")
    event = record(args_from_file(input_path))
    # python -I n'ajoute pas le dossier du script au chemin d'import : l'ajouter explicitement.
    folder = str(Path(__file__).resolve().parent)
    if folder not in sys.path:
        sys.path.insert(0, folder)
    from review_usage import generate  # import tardif : review_usage importe ce module

    try:
        review = generate(threshold)
    except (OSError, TimeoutError, ValueError) as exc:
        # L'audit est déjà enregistré : ne pas inviter à relancer finish, ce qui le doublerait.
        review = {"generated": False, "error": str(exc), "retry": "review_usage.py"}
    result: dict[str, Any] = {"record": event, "review": review}
    try:
        if remove_input:
            Path(input_path).unlink(missing_ok=True)
        result["status"] = status(threshold)
    except (OSError, ValueError) as exc:
        result["warning"] = f"audit enregistré ; ne pas relancer finish : {exc}"
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    record_parser = subparsers.add_parser("record")
    record_parser.add_argument("--input", help="fichier JSON contenant tous les arguments")
    record_parser.add_argument("--project-root")
    record_parser.add_argument("--artifact-kind", choices=sorted(ARTIFACT_KINDS))
    record_parser.add_argument("--trigger")
    record_parser.add_argument("--audience")
    record_parser.add_argument("--channel")
    record_parser.add_argument("--target-stage", choices=sorted(TARGET_STAGES))
    record_parser.add_argument("--finding", action="append", default=[])
    record_parser.add_argument("--improvement", action="append", default=[])
    record_parser.add_argument("--decision", action="append", default=[])
    record_parser.add_argument("--verification", action="append", default=[])
    record_parser.add_argument("--outcome")
    record_parser.add_argument("--completed", action="store_true")
    status_parser = subparsers.add_parser("status")
    status_parser.add_argument("--threshold", type=int, default=DEFAULT_THRESHOLD)
    subparsers.add_parser("issues")
    finish_parser = subparsers.add_parser(
        "finish", help="record --input, puis bilan éventuel et état, en un seul appel"
    )
    finish_parser.add_argument("--input", required=True, help="fichier JSON de record")
    finish_parser.add_argument("--threshold", type=int, default=DEFAULT_THRESHOLD)
    finish_parser.add_argument(
        "--remove-input", action="store_true", help="supprimer le fichier après succès"
    )
    return parser


def utf8_stdout() -> None:
    """Sortie JSON en UTF-8 quel que soit le code de page (cp1252 sous Windows)."""
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    utf8_stdout()
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "record" and args.input:
        mixed = [key for key in REQUIRED_RECORD_FIELDS if getattr(args, key) is not None]
        if mixed or any(getattr(args, key) for key in LIST_RECORD_FIELDS) or args.completed:
            parser.error("--input exclut les autres options de record")
    if args.command == "record" and not args.input:
        missing = [key for key in REQUIRED_RECORD_FIELDS if getattr(args, key) is None]
        if missing:
            parser.error(
                "record exige --input ou "
                + ", ".join("--" + key.replace("_", "-") for key in missing)
            )
    try:
        if args.command == "record":
            result = record(args_from_file(args.input) if args.input else args)
        elif args.command == "issues":
            result = issues()
        elif args.command == "finish":
            result = finish(args.input, args.threshold, args.remove_input)
        else:
            result = status(args.threshold)
    except (OSError, TimeoutError, ValueError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 1
    print(json.dumps({"ok": True, **result}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
