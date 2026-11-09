# Text conversion (L551, L555 correction)

Scope: `text NAME "..."` declarations in the baseline converter (`tools/bridge c|python`,
modes `C`/`P` of `src/toc.om`). The seeded frontends (`tools/bridge-seeded`, all other modes)
keep their previous behavior and refuse text. Only `src/toc.om` implements conversion.

1. Lexing. A quote starts a text token only while `parse_tx` reads a declaration value
   (`qtext`), so note lines, cabi directives and every other line keep their earlier tokens.
   The span rules match the pinned seed's `tok_text`: the text ends at an unescaped quote on the
   same line; a raw LF, end of input inside the quotes or a non-blank byte right after the closing
   quote is error 22. Any further token on the declaration line is error 16 (the seed refuses it
   first, error 5). The token kind is 5 (kind 4 is a seeded float literal).
2. Decoding. Exactly `\n`, `\t`, `\\` and `\"` are decoded; any other escape is error 22. Raw
   NUL, CR, tab and bytes 128-255 are kept. Decoded bytes go into one fixed 32,768-byte pool;
   overflow is error 14. Texts share the eight-entry global table with global arrays (error 14
   beyond), each with its pool offset, uchar element type, exact length and a read-only flag.
   Empty text has length zero.
3. Access. `get`, `len`, `write` and readonly `view` arguments are accepted. `put`, `read` and
   `edit` arguments are refused (error 20), after the seed already refused them with the same code.
   Inline quoted expressions are refused by the seed (error 16) before the converter runs.
4. C output. `static const uint8_t gN[n]={b0,b1,...,};` with decimal initializers only, so no
   source byte reaches target syntax, and `static const uint64_t gN_n=n;`, so neither the bytes nor
   the bound that `o_get` checks can be changed or linked from outside the unit. Empty text uses a
   one-byte placeholder `{0}` with logical length `gN_n=0`, never an implicit terminator. Readonly
   view parameters (internal and exported) are `const void *`.
5. Python output. `gN=bytes((b0,b1,...,))`. An exported function's readonly `view uchar` parameter
   accepts `bytes` or `bytearray`; an `edit` parameter still requires `bytearray`; other widths
   still require a list of valid values; length mismatches still return `(8, None)`.
6. Notes. Outside cabi library modes, `tok` skips a note body untokenized (`skipline`), as the seed
   does, so note bytes such as raw NUL no longer cause a converter-only error 16. Cabi library
   modes still read their `note cabi` directives token by token.

Verification: `python3 tests/text.py` (native/C/Python byte and status agreement for 380 sources,
two targets each; 20 direct converter runs that bypass the seed, one accepted and nine refusals in
both targets; 16 controls: valid compiled emitter mutants, emitted-storage and length mutants and
library callers), `tools/test.sh` (runs it), the seeded suites and `evidence/text-native/`.
