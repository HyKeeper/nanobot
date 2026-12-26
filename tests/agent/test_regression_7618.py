"""Regression test for history.jsonl lines containing invalid UTF-8 bytes.

A single undecodable byte in ``memory/history.jsonl`` used to make the whole
journal unreadable (``UnicodeDecodeError`` while iterating the file) and, when
the bad byte sat within the last 4096 bytes, also made ``append_history``
impossible because ``_next_cursor`` had to fall back to a full scan.
"""

from pathlib import Path

from nanobot.agent.memory import MemoryStore


def test_invalid_utf8_history_line_is_skipped_not_fatal(tmp_path: Path) -> None:
    store = MemoryStore(tmp_path / "utf8_history")
    assert store.append_history("first entry") == 1

    bad_line = b'{"cursor": 2, "timestamp": "2026-12-26 10:00", "content": "caf\xe9"}\n'
    good_line = b'{"cursor": 3, "timestamp": "2026-12-26 10:01", "content": "third entry"}\n'
    with open(store.history_file, "ab") as handle:
        handle.write(bad_line)
        handle.write(good_line)

    entries = store.read_unprocessed_history(since_cursor=0)
    cursors = [entry["cursor"] for entry in entries]
    # The undecodable line must not take down the whole journal: the valid rows
    # before and after it are still served, in order, and the file stays writable.
    assert cursors == sorted(cursors)
    assert 1 in cursors and 3 in cursors
    assert [e["content"] for e in entries if e["cursor"] == 3] == ["third entry"]

    prompt = store.build_dream_prompt()
    assert prompt is not None
    _, last_cursor = prompt
    assert last_cursor == 3

    assert store.append_history("fourth entry") == 4
    appended = store.read_unprocessed_history(since_cursor=3)
    assert [e["content"] for e in appended] == ["fourth entry"]
