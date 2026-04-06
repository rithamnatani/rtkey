# Weighted Mixed Corpus Symbol Analysis

- Source blend: Python 60%, Cpp 20%, JavaScript 10%, bash 10%
- C source assumption: `examples/corpora/cpp.txt`
- Mixed corpus file: `tmp/weighted_mixed_cpp_python_js_bash.txt`
- Mix construction: evenly sampled lines from each source, interleaved in a 6/2/1/1 cycle
- Symbol definition: every character that is not a letter or digit
- Repeat definition: same-line adjacent identical symbols only

## Summary
- Total symbol characters: 399861
- Unique symbol characters: 51
- Same-line repeat pairs: 148358
- Unique repeated symbols: 32

## Full Frequency Table
| Symbol | Count |
| --- | ---: |
| `<space>` | 229587 |
| `<newline>` | 30650 |
| `_` | 18999 |
| `.` | 14152 |
| `"` | 13153 |
| `)` | 11107 |
| `(` | 11058 |
| `:` | 9611 |
| `,` | 9308 |
| `=` | 8198 |
| `/` | 4926 |
| `-` | 4118 |
| `;` | 3816 |
| ``` | 3385 |
| `'` | 3299 |
| `[` | 3186 |
| `]` | 3146 |
| `}` | 2110 |
| `{` | 2052 |
| `#` | 2044 |
| `>` | 1889 |
| `*` | 1700 |
| `\\` | 1552 |
| `<` | 1397 |
| `$` | 1339 |
| `+` | 805 |
| `@` | 783 |
| `|` | 728 |
| `&` | 649 |
| `!` | 356 |
| `<tab>` | 196 |
| `%` | 193 |
| `?` | 156 |
| `~` | 155 |
| `^` | 38 |
| `\u25be` | 4 |
| `\u2022` | 2 |
| `\U0001f62c` | 1 |
| `\x1b` | 1 |
| `\u2502` | 1 |
| `\u2026` | 1 |
| `\u2715` | 1 |
| `\u26a0` | 1 |
| `\U0001f551` | 1 |
| `\U0001f55d` | 1 |
| `\u2716` | 1 |
| `\u2638` | 1 |
| `\ufe0f` | 1 |
| `\xa9` | 1 |
| `\u2265` | 1 |
| `\u2705` | 1 |

## Repeat Table
| Symbol | Count |
| --- | ---: |
| `<space>` | 135891 |
| `/` | 1642 |
| `"` | 1423 |
| `-` | 1283 |
| `:` | 1262 |
| `=` | 1119 |
| `_` | 1117 |
| ``` | 1067 |
| `)` | 704 |
| `.` | 572 |
| `*` | 512 |
| `#` | 413 |
| `&` | 173 |
| `[` | 167 |
| `(` | 156 |
| `]` | 151 |
| `<` | 147 |
| `|` | 124 |
| `+` | 121 |
| `<tab>` | 84 |
| `}` | 64 |
| `;` | 49 |
| `{` | 40 |
| `\\` | 22 |
| `>` | 19 |
| `'` | 13 |
| `~` | 10 |
| `%` | 5 |
| `$` | 4 |
| `?` | 2 |
| `!` | 1 |
| `@` | 1 |
