#!/usr/bin/env python3
"""Find and rank dictionary words matching a partially known phrase."""

from __future__ import annotations

import argparse
from io import StringIO
import json
import re
import sys
import tempfile
from contextlib import redirect_stdout
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Sequence


@dataclass
class Candidate:
    """A matching word and the signals contributing to its score."""

    word: str
    score: float
    signals: list[str]


def load_wordlist(path: Path) -> list[str]:
    """Load unique alphabetic words, preserving their frequency order."""
    words: list[str] = []
    seen: set[str] = set()
    with path.open(encoding="utf-8") as word_file:
        for line in word_file:
            word = line.strip().upper()
            if word.isalpha() and word not in seen:
                words.append(word)
                seen.add(word)
    return words


def matches(pattern: str, word: str) -> bool:
    """Return whether a word matches a pattern where '?' is one letter."""
    return (
        len(pattern) == len(word)
        and all(p == "?" or p.upper() == letter.upper()
                for p, letter in zip(pattern, word))
    )


def length_bonus(length: int) -> float:
    """Give common word lengths a small plausibility bonus."""
    if 4 <= length <= 8:
        return 1.0
    if length in (3, 9):
        return 0.5
    return 0.0


def rank_words(pattern: str, words: Sequence[str], hint: str) -> list[Candidate]:
    """Rank matches by wordlist frequency, hint occurrence, and length."""
    hint_words = set(re.findall(r"[A-Z]+", hint.upper()))
    candidates: list[Candidate] = []
    total = max(len(words) - 1, 1)
    for index, word in enumerate(words):
        if not matches(pattern, word):
            continue
        frequency = 2.0 * (1.0 - index / total)
        hinted = word in hint_words
        length = length_bonus(len(word))
        score = frequency + (10.0 if hinted else 0.0) + length
        signals = [f"frequency +{frequency:.2f}"]
        if hinted:
            signals.append("hint +10.00")
        if length:
            signals.append(f"length +{length:.2f}")
        candidates.append(Candidate(word, round(score, 2), signals))
    return sorted(candidates, key=lambda item: (-item.score, item.word))


def build_parser() -> argparse.ArgumentParser:
    """Create the command-line argument parser."""
    parser = argparse.ArgumentParser(
        description="Find and rank words matching a partially known phrase."
    )
    parser.add_argument("pattern", nargs="?", help='Pattern, e.g. "E?R? P?I?T?"')
    parser.add_argument("--words", type=int, help="number of word slots")
    parser.add_argument("--letters", type=int, help="total number of letters")
    parser.add_argument("--hint", default="", help="hint text")
    parser.add_argument("--wordlist", type=Path, help="one word per line")
    parser.add_argument("--top", type=int, default=8, help="results per slot")
    parser.add_argument("--explain", action="store_true", help="show match counts")
    parser.add_argument(
        "--stats", action="store_true", help="show match counts and total candidates"
    )
    parser.add_argument("--json", action="store_true", help="emit JSON")
    parser.add_argument("--selftest", action="store_true", help="run built-in tests")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return its process exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.selftest:
        return run_selftest()
    if not args.pattern or args.words is None or args.letters is None:
        parser.error("pattern, --words, and --letters are required")
    if args.words < 1 or args.letters < 1 or args.top < 1:
        parser.error("--words, --letters, and --top must be positive")

    slots = args.pattern.split()
    if len(slots) != args.words:
        parser.error(f"pattern has {len(slots)} slots, expected {args.words}")
    if any(not re.fullmatch(r"[A-Za-z?]+", slot) for slot in slots):
        parser.error("pattern slots may contain only letters and '?'")
    if sum(map(len, slots)) != args.letters:
        parser.error(
            f"pattern has {sum(map(len, slots))} letters, expected {args.letters}"
        )

    wordlist_path = args.wordlist or Path("wordlist.txt")
    if not wordlist_path.is_file():
        parser.error(f"wordlist not found: {wordlist_path}")
    try:
        words = load_wordlist(wordlist_path)
    except OSError as error:
        parser.error(f"cannot read wordlist: {error}")

    results = []
    for slot in slots:
        candidates = rank_words(slot.upper(), words, args.hint)
        results.append({
            "pattern": slot.upper(),
            "match_count": len(candidates),
            "candidates": [asdict(item) for item in candidates[:args.top]],
        })

    if args.stats:
        for result in results:
            print(f"{result['pattern']}: {result['match_count']}")
        total_candidates = sum(result["match_count"] for result in results)
        print(f"Total candidates: {total_candidates}")
    elif args.json:
        print(json.dumps({"slots": results}, indent=2))
    else:
        for result in results:
            print(f"\n{result['pattern']}")
            if args.explain:
                print(f"{result['match_count']} dictionary words matched")
            print(f"{'Rank':>4}  {'Candidate':<18} {'Score':>7}  Signals")
            for rank, item in enumerate(result["candidates"], 1):
                print(
                    f"{rank:>4}  {item['word']:<18} {item['score']:>7.2f}  "
                    f"{', '.join(item['signals'])}"
                )
            if not result["candidates"]:
                print("   No matches.")
    return 0


def run_selftest() -> int:
    """Run focused assertions for matching, ranking, and JSON output."""
    try:
        assert matches("E?R?", "EARN")
        assert not matches("E?R?", "EARNS")
        words = ["PEAR", "PAIR", "PEER"]
        ranked = rank_words("P??R", words, "a pair of pears")
        assert ranked[0].word == "PAIR"
        assert ranked[0].score > ranked[1].score

        with tempfile.TemporaryDirectory() as directory:
            wordlist = Path(directory) / "words.txt"
            wordlist.write_text("PEAR\nPAIR\nPEER\n", encoding="utf-8")
            stream = StringIO()
            with redirect_stdout(stream):
                code = main([
                    "P??R", "--words", "1", "--letters", "4", "--hint",
                    "pair", "--wordlist", str(wordlist), "--json",
                ])
            payload = json.loads(stream.getvalue())
            assert code == 0
            assert payload["slots"][0]["candidates"][0]["word"] == "PAIR"
            stream = StringIO()
            with redirect_stdout(stream):
                code = main([
                    "P??R P??R", "--words", "2", "--letters", "8", "--wordlist",
                    str(wordlist), "--stats",
                ])
            assert code == 0 and stream.getvalue() == (
                "P??R: 3\nP??R: 3\nTotal candidates: 6\n"
            )
        print("Selftest passed.")
        return 0
    except (AssertionError, OSError, json.JSONDecodeError) as error:
        print(f"Selftest failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
