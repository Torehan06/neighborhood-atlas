#!/usr/bin/env python3
"""Check the locale files in site/i18n/locales.

  python3 pipeline/i18n_check.py            errors fail (exit 1); untranslated keys are only counted
  python3 pipeline/i18n_check.py --strict   untranslated keys fail too
  python3 pipeline/i18n_check.py --missing  list untranslated keys per language (JSON), for filling them in

English (en) is the source. For every other language each message must:
  - use the same placeholders as English, spelled the same,
  - give every plural form the language needs (Intl.PluralRules categories) and an `other`,
  - keep the same HTML tags (only b, i, code, a, br, kbd, em, span are allowed),
  - have balanced braces.
"""
import json, re, sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCALES = ROOT / "site" / "i18n" / "locales"
REF_DIRS = (ROOT / "site", ROOT / "pipeline" / "world")
REF_ATTR_RE = re.compile(r'data-i18n(?:-html)?=["\']([^"\']+)["\']')
REF_ATTR_MAP_RE = re.compile(r'data-i18n-attr=["\']([^"\']+)["\']')
REF_CALL_RE = re.compile(r'\b(?:I18n|I)\.(?:t|th)\(\s*["\']([^"\']+)["\']')
LANGS = ["en", "tr", "fr", "kk", "de", "es", "it", "ja", "nl", "sv", "ru", "ca", "pt", "ko", "zh-Hans", "zh-Hant", "ar", "pl", "uk", "el", "ro", "id", "hi", "fa", "cs", "hu"]
# Intl.PluralRules(lang).resolvedOptions().pluralCategories
PLURALS = {
    "en": "one other", "tr": "one other", "fr": "one many other", "kk": "one other", "de": "one other", "es": "one many other",
    "it": "one many other", "ja": "other", "nl": "one other", "sv": "one other", "ru": "one few many other", "ca": "one many other",
    "pt": "one many other", "ko": "other", "zh-Hans": "other", "zh-Hant": "other", "ar": "zero one two few many other",
    "pl": "one few many other", "uk": "one few many other", "el": "one other", "ro": "one few other", "id": "other",
    "hi": "one other", "fa": "one other", "cs": "one few many other", "hu": "one other",
}
TAGS = {"b", "i", "code", "a", "br", "kbd", "em", "span"}


def groups(s):
    """Top-level {...} groups of a message, as (name, kind, options-text)."""
    out, i = [], 0
    while i < len(s):
        if s[i] != "{": i += 1; continue
        d, j = 0, i
        while j < len(s):
            if s[j] == "{": d += 1
            elif s[j] == "}":
                d -= 1
                if d == 0: break
            j += 1
        if d: raise ValueError("unbalanced braces")
        inner = s[i + 1:j]; i = j + 1
        if "," not in inner: out.append((inner.strip(), "value", "")); continue
        name, rest = inner.split(",", 1)
        kind, _, opts = rest.partition(",")
        out.append((name.strip(), kind.strip(), opts))
    return out


def selectors(opts):
    sels, i = [], 0
    while i < len(opts):
        while i < len(opts) and opts[i].isspace(): i += 1
        k = i
        while k < len(opts) and opts[k] != "{" and not opts[k].isspace(): k += 1
        sel = opts[i:k]
        while k < len(opts) and opts[k] != "{": k += 1
        if k >= len(opts): break
        d, j = 0, k
        while j < len(opts):
            if opts[j] == "{": d += 1
            elif opts[j] == "}":
                d -= 1
                if d == 0: break
            j += 1
        body = opts[k + 1:j]; sels.append((sel, body)); i = j + 1
    return sels


def names(s):
    """All variables used, including those inside plural/select bodies."""
    out = Counter()
    for name, kind, opts in groups(s):
        out[name] += 1
        for _, body in selectors(opts): out.update(names(body))
    return out


def tags(s): return Counter(re.findall(r"</?([a-zA-Z][a-zA-Z0-9]*)", s))


def markup(s):
    # Messages can be rendered as HTML. Attribute values and code literals must
    # remain identical, even if the translated sentence reorders its clauses.
    return Counter(re.findall(r"<code>.*?</code>|</?[a-zA-Z][^>]*>", s))


def check_msg(lang, key, en, msg):
    errs = []
    try:
        if set(names(en)) != set(names(msg)): errs.append(f"placeholders differ: en {sorted(names(en))} vs {sorted(names(msg))}")
        for name, kind, opts in groups(msg):
            if kind == "plural":
                have = {s for s, _ in selectors(opts)}
                need = set(PLURALS[lang].split())
                miss = need - have
                if miss: errs.append(f"plural '{name}' lacks forms {sorted(miss)}")
                bad = {s for s in have if s not in need and not s.startswith("=")}
                if bad: errs.append(f"plural '{name}' has forms this language doesn't use: {sorted(bad)}")
    except ValueError as e:
        errs.append(str(e))
    te, tm = tags(en), tags(msg)
    if te != tm: errs.append(f"HTML tags differ: en {dict(te)} vs {dict(tm)}")
    if markup(en) != markup(msg): errs.append("HTML attributes, markup or code literals changed")
    if set(tm) - TAGS: errs.append(f"disallowed tags {sorted(set(tm) - TAGS)}")
    return errs


def check_refs(en):
    """Verify static i18n key references in site/ and pipeline/world/ exist in English."""
    problems = 0
    for base_dir in REF_DIRS:
        if not base_dir.exists():
            continue
        for p in sorted(base_dir.rglob("*")):
            if not p.is_file() or p.suffix not in {".html", ".js", ".mjs"}:
                continue
            if LOCALES in p.parents:
                continue
            rel = p.relative_to(ROOT).as_posix()
            for lineno, line in enumerate(p.read_text("utf-8", errors="ignore").splitlines(), 1):
                for m in REF_ATTR_RE.finditer(line):
                    key = m.group(1)
                    if key not in en:
                        print(f"{rel}:{lineno}: unknown i18n key {key}")
                        problems += 1
                for m in REF_ATTR_MAP_RE.finditer(line):
                    for pair in m.group(1).split(";"):
                        _, sep, key = pair.partition(":")
                        key = key.strip()
                        if sep and key and key not in en:
                            print(f"{rel}:{lineno}: unknown i18n key {key}")
                            problems += 1
                for m in REF_CALL_RE.finditer(line):
                    key = m.group(1)
                    if not key.endswith(".") and key not in en:
                        print(f"{rel}:{lineno}: unknown i18n key {key}")
                        problems += 1
    return problems


def main():
    strict, listing = "--strict" in sys.argv, "--missing" in sys.argv
    en_files = {f.stem: json.loads(f.read_text("utf-8")) for f in sorted((LOCALES / "en").glob("*.json"))}
    en = {k: v for d in en_files.values() for k, v in d.items()}
    # English itself: valid syntax
    problems, untranslated, missing = 0, {}, {}
    for key, msg in en.items():
        try: names(msg)
        except ValueError as e: print(f"en/{key}: {e}"); problems += 1
    for lang in LANGS[1:]:
        miss = {}
        for ns, base in en_files.items():
            f = LOCALES / lang / f"{ns}.json"
            have = json.loads(f.read_text("utf-8")) if f.exists() else {}
            for key in have:
                if key not in base: print(f"{lang}/{ns}: unknown key {key}"); problems += 1
            for key, msg in have.items():
                if key not in base: continue
                if not isinstance(msg, str) or not msg.strip(): print(f"{lang}/{key}: empty"); problems += 1; continue
                for e in check_msg(lang, key, base[key], msg): print(f"{lang}/{key}: {e}"); problems += 1
            for key in base:
                if key not in have: miss.setdefault(ns, {})[key] = base[key]
        missing[lang] = miss
        untranslated[lang] = sum(len(v) for v in miss.values())
    problems += check_refs(en)
    if listing:
        print(json.dumps(missing, ensure_ascii=False, indent=1)); return 0
    total = len(en)
    done = sum(1 for n in untranslated.values() if n == 0)
    print(f"{len(en_files)} namespaces, {total} English messages, {done}/{len(LANGS) - 1} languages complete")
    for lang, n in untranslated.items():
        if n: print(f"  {lang}: {n} untranslated")
    if problems: print(f"{problems} problems"); return 1
    return 1 if strict and any(untranslated.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
