"""Reproducible, isolated version of the live demonstration (no real event data)."""
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from scoring import (
    ScoreStore, ScoringError, create_card, generate_judge_keys, generate_desk_keys,
)


def run_demo():
    # These fictional demo passphrases protect temporary keys only.
    with TemporaryDirectory(prefix="ceng625-demo-") as directory:
        root = Path(directory)
        judge_private, judge_public = root / "judge_private.pem", root / "judge_public.pem"
        desk_private, desk_public = root / "desk_private.pem", root / "desk_public.pem"
        judge_password, desk_password = "Temporary-Judge-Demo!", "Temporary-Desk-Demo!"
        generate_judge_keys(judge_private, judge_public, judge_password)
        generate_desk_keys(desk_private, desk_public, desk_password)

        db = root / "scores.sqlite"
        store = ScoreStore(db)
        store.register_judge("JUDGE-A", judge_public)
        store.assign("MAKEX-DEMO", "TEAM-01", "1", "JUDGE-A")

        def card(points, filename, run="1"):
            return create_card(
                "JUDGE-A", "MAKEX-DEMO", "TEAM-01", run, points,
                judge_private, judge_password, desk_public, root / filename,
            )

        def submit(file):
            result = store.import_card(file, desk_private, desk_password)
            return result.status, store.total()

        original = card(82, "original.json")
        result = submit(original)
        print("Original card:      ", result)
        assert result == ("accepted", 82)

        # A different ScoreStore instance loads the same database from disk.
        duplicate = root / "renamed_copy.json"
        shutil.copyfile(original, duplicate)
        store = ScoreStore(db)
        result = submit(duplicate)
        print("Replay after reopen:", result)
        assert result == ("duplicate", 82)

        result = submit(card(92, "changed_score.json"))
        print("Signed conflict:    ", result)
        assert result == ("conflict", 82)
        assert len(store.list_conflicts()) == 1

        tampered = json.loads(original.read_text(encoding="utf-8"))
        ciphertext = tampered["ciphertext"]
        tampered["ciphertext"] = ("B" if ciphertext[0] == "A" else "A") + ciphertext[1:]
        modified = root / "tampered.json"
        modified.write_text(json.dumps(tampered), encoding="utf-8")

        def reject(label, action):
            try:
                action()
            except ScoringError:
                print(f"{label:20} rejected (total {store.total()})")
                assert store.total() == 82
            else:
                raise AssertionError(f"{label} was not rejected")

        reject("Altered ciphertext:", lambda: submit(modified))
        reject("Unassigned run:", lambda: submit(card(82, "unassigned.json", run="2")))
        reject("Invalid score:", lambda: card(101, "invalid.json"))
        print("Demo complete. Original official score: 82 points.")


if __name__ == "__main__":
    run_demo()
