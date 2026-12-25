"""exercise raw imports, links and lookup without a live vault or letterly."""

import json
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[1]
SEARCH = SKILLS / "obsidian-similar-notes/scripts/find_similar.py"
LINK = SKILLS / "obsidian-semantic-linker/scripts/link_notes.py"
PROCESS = SKILLS / "letterly-process/scripts/process.py"
FLOW = SKILLS / "letterly-automation/scripts/workflow.py"
METADATA = SKILLS / "generate-metadata/scripts/generate_metadata.py"


class NoteFlow(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.vault = Path(tmp.name).resolve()
        self.index = self.vault / ".smart-env/smart_sources"
        self.index.mkdir(parents=True)
        self.batch = self.vault / "batch"
        self.batch.mkdir()
        self.inbox = self.vault / "unprocessed"
        self.done = self.vault / "My Outputs/Transcriptions"

    def run_cli(self, script: Path, *args: str, ok: bool = True) -> str:
        run = subprocess.run([sys.executable, script, *args], cwd=self.vault, text=True, capture_output=True, timeout=15)
        self.assertEqual(run.returncode == 0, ok, run.stderr or run.stdout)
        return run.stdout + run.stderr

    def index_notes(self, *names: str) -> None:
        rows = []
        for i, name in enumerate(names):
            slot = {"file": "mf_test", "file_i": i}
            entry = {"smart_sources:" + name: {"path": name, "embedding": {"default": {"mf_test": slot}}}}
            rows.append(json.dumps(entry)[1:-1] + ",")
        (self.index / "smart_sources.ajson").write_text("\n".join(rows))
        (self.index / "mf_test").write_bytes(struct.pack("<384f", 1, *([0] * 383)) * len(names))

    def test_search_and_link_agree_with_only_the_current_index(self) -> None:
        self.index_notes("Violin.md", "Piano.md", "Z deleted.md")
        for name in ["Violin", "Piano"]:
            (self.vault / f"{name}.md").write_text(name)
        result = self.run_cli(SEARCH, "Violin.md", "--top", "1")
        self.assertIn("Piano.md", result)
        self.assertNotIn("Z deleted", result)
        for _ in range(2):
            self.run_cli(LINK, str(self.vault), "Violin.md")
        self.assertEqual((self.vault / "Violin.md").read_text().count("[[Piano]]"), 1)

    def test_legacy_sections_and_replaced_vectors(self) -> None:
        legacy = self.index.parent / "multi"
        legacy.mkdir()
        for name in ["A", "B"]:
            (self.vault / f"{name}.md").write_text(name)
            vector = {"embeddings": {"TaylorAI/bge-micro-v2": {"vec": [1.0, 0.0]}}}
            (legacy / f"{name}.ajson").write_text(json.dumps({
                f"smart_sources:{name}.md": vector, f"smart_blocks:{name}.md#Part": vector,
            })[1:-1])
        self.assertEqual(self.run_cli(SEARCH, "A.md").count("B.md"), 2)
        self.index_notes("A.md", "B.md")
        (self.index / "mf_test").write_bytes(struct.pack("<768f", 1, *([0] * 384), 1, *([0] * 382)))
        self.assertEqual(self.run_cli(SEARCH, "A.md").count("B.md"), 1)

    def batch_notes(self, *entries: tuple[int, str]) -> None:
        notes = []
        for number, title in entries:
            text = f"Original words of recording {number}."
            notes.append({"note_id": number, "rewrite_id": number + 10, "title": title,
                          "chars": len(text), "created": 1797000000000})
            (self.batch / f"{number + 10}.txt").write_text(text)
        (self.batch / "manifest.json").write_text(json.dumps({"notes": notes}))

    def test_same_title_different_recordings_and_repeated_rewrites(self) -> None:
        self.batch_notes((1, "Walk"), (2, "Walk"), (1, "Changed title"))
        self.run_cli(PROCESS, "import", str(self.batch), "--plan")
        self.assertEqual(list(self.inbox.glob("*.md")), [])
        self.run_cli(PROCESS, "import", str(self.batch))
        self.run_cli(PROCESS, "import", str(self.batch))
        notes = [p.read_text() for p in self.inbox.glob("*.md")]
        self.assertEqual(len(notes), 2)
        for n in [1, 2]:
            self.assertEqual(sum(f"recording {n}." in text for text in notes), 1)
        (self.inbox / "Old.md").write_text("legacy note without identifiers")
        self.batch_notes((3, "Old"), (4, "Cut short"))
        (self.batch / "14.txt").write_text("Cut")
        self.run_cli(PROCESS, "import", str(self.batch), ok=False)
        self.assertEqual(len(list(self.inbox.glob("*.md"))), 3)

    def test_finished_notes_require_metadata_and_never_replace_another_take(self) -> None:
        self.batch_notes((1, "First"), (2, "Second"), (3, "Third"))
        self.run_cli(FLOW, "import", str(self.batch))
        self.assertIn("2026-12-04", self.run_cli(FLOW, "window"))
        for title in ["First", "Second"]:
            self.run_cli(METADATA, "apply", f"unprocessed/{title}.md", "--metadata-json",
                         json.dumps({"note_types": ["content_idea"], "summary": "a musical idea"}))
        self.index_notes("unprocessed/First.md", "unprocessed/Second.md", "Take.md")
        (self.vault / "Take.md").write_text("an earlier idea")
        (self.index.parent / "multi").mkdir()
        self.done.mkdir(parents=True)
        (self.done / "First.md").write_text("a different take")
        result = self.run_cli(FLOW, "finish", ok=False)
        self.assertIn("First.md", result)
        self.assertEqual((self.done / "First.md").read_text(), "a different take")
        self.assertIn("recording 1.", (self.inbox / "First.md").read_text())
        self.assertIn("[[Take]]", (self.done / "Second.md").read_text())
        self.assertTrue((self.inbox / "Third.md").exists())

    def test_renamed_note_with_long_metadata_is_still_the_same_rewrite(self) -> None:
        self.done.mkdir(parents=True)
        header = "---\nletterly_note_id: 1\nletterly_rewrite_id: 11\nCreated: 2026-12-11T14:40:00\n"
        (self.done / "Archived.md").write_text(header + "summary: " + "x" * 5000 + "\n---\noriginal")
        self.batch_notes((1, "Renamed"))
        self.assertIn("skipped: Renamed", self.run_cli(PROCESS, "import", str(self.batch)))
        self.assertEqual(list(self.inbox.glob("*.md")), [])
        self.assertIn("2026-12-04", self.run_cli(PROCESS, "window"))


if __name__ == "__main__":
    unittest.main()
