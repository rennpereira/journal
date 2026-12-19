# JOURNAL-002 — Replacing eval() with an Allowlist

Date: 2026-12-19
Focus: safe math expression parser in Python with `ast`

## What I learned

`eval()` does not calculate; it executes text as Python code. If that text comes from a user, whoever types controls the program (CWE-95, code injection).

The `ast` module does the opposite: it only reads the structure of an expression as a tree of nodes, without executing anything. That makes an allowlist possible — accept only what a calculator needs and reject everything else by default:

- Numbers (`int`/`float` only; `bool`, `complex` and text are rejected).
- Binary operations `+ - * / // % **` and unary `+`/`-`.
- Names, function calls, attributes and every other node type are refused before any calculation.

Allowlisting stops code execution, but not resource abuse, so the parser also has limits: input length, node count, tree depth, and a size estimate before computing powers, so `9**9**9` is refused fast instead of trying to build a gigantic number. Every rejection raises the same generic error, with no internal details and no fallback to `eval()`.

The code was generated with AI assistance, then reviewed and tested: 10 unit tests cover valid expressions, precedence, division by zero, code-execution attempts and resource limits. Code and tests live in `scripts/`.

Honorable mention: prompt engineering proved to be a real differentiator here, but only because it was paired with domain knowledge. The prompt carried a security spec — allowlist, limits, attack cases, generic errors — and the review loop caught what the first version missed. Without knowing what to ask for and what to check, a prompt only produces faster output; with that knowledge, it becomes leverage.

## Errors and gaps

- My first review probes found two inputs the parser accepted that a calculator does not need: comments (`1+2 # comment`) and underscores in numbers (`1_000+1`). Not code execution, but unnecessary surface. Fixed with a strict ASCII character allowlist checked before parsing.
- The design still relies on Python's own parser reading the input first; the character filter and size limits keep that surface small, but a hand-written parser would remove it entirely. Noted for later.
- Floats keep their usual rounding surprises (`0.1 + 0.2`). `decimal.Decimal` is the known answer if this ever becomes financial.

## What comes next

A small local AppSec lab: run a deliberately vulnerable local app, find one classic flaw with my own eyes, and write down how it works before touching any tool.
