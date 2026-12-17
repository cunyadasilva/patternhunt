# patternhunt

patternhunt finds dictionary words that fit a phrase with partially known
letters. It matches `?` as one unknown letter, ranks candidates for each word
slot, and can print either readable tables or JSON.

## Usage

```sh
python3 patternhunt.py "P??R" --words 1 --letters 4 --hint "pair of pears" --top 3
python3 patternhunt.py "E?R? P?I?T?" --words 2 --letters 10 --hint "bird of prey" --explain
python3 patternhunt.py "P??R" --words 1 --letters 4 --stats
python3 patternhunt.py "P??R" --words 1 --letters 4 --hint "pair" --json
```

Run `python3 patternhunt.py --help` for the full CLI options.

## How the ranking works

Every candidate receives three signals: its position in the ordered wordlist
(`frequency`), a large bonus when the word appears in the hint, and a small
bonus for a plausible word length.

## Why

patternhunt was built in about a minute with GitHub Copilot Fusion in the
Copilot CLI, from a single prompt, and `python3 patternhunt.py --selftest`
passes.
