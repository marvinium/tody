# Are We Fast Yet results

Measured 2026-10-29 on macOS arm64 by `python3 scripts/awfy.py --report bench/awfy`,
with:

- Tody on Chez Scheme 10.4.1
- Apple clang version 21.0.0 (clang-2100.3.34.2)
- openjdk version "27.0.1.0.3" 2026-10-24
- Lua 5.5.1

The C++, Java and Lua programs are the official AWFY implementations at commit
`74306fe`; the Tody ports are in `tody/` (see `README.md`).

Time is milliseconds per iteration at the standard inner size: the mean of the second half of
the iterations, the first half being warm-up. Memory is the peak RSS of the whole process.
Iterations per run: Tody 30, C++ 30, Java 100, Lua 10. Lower is better in every column.
Charts: `results.html` in this directory.

| benchmark | inner | Tody ms | Tody MB | C++ ms | C++ MB | Java ms | Java MB | Lua ms | Lua MB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| DeltaBlue | 12,000 | 81.9 | 77.8 | 6.51 | 10.0 | 6.35 | 173.0 | 242 | 71.3 |
| Richards | 100 | 235 | 53.2 | 40.8 | 1.9 | 38.7 | 51.5 | 1,878 | 2.1 |
| Json | 100 | 30.2 | 53.2 | 13.9 | 2.3 | 31.3 | 427.4 | 414 | 5.1 |
| CD | 250 | 201 | 55.2 | 13.1 | 2.8 | 16.9 | 160.5 | 952 | 5.8 |
| Havlak | 1,500 | 296 | 92.1 | 35.8 | 7.4 | 24.9 | 1225.2 | 2,054 | 78.5 |
| Bounce | 1,500 | 55.3 | 53.2 | 6.41 | 1.7 | 7.24 | 82.1 | 454 | 2.3 |
| List | 1,500 | 14.8 | 39.9 | 11.2 | 1.8 | 13.6 | 59.3 | 372 | 2.1 |
| Mandelbrot | 500 | 20.4 | 51.1 | 15.9 | 1.8 | 15.4 | 43.6 | 158 | 2.0 |
| NBody | 250,000 | 45.4 | 53.2 | 7.34 | 1.8 | 8.11 | 43.9 | 333 | 2.0 |
| Permute | 1,000 | 76.7 | 51.1 | 6.27 | 1.8 | 12.7 | 47.5 | 461 | 2.1 |
| Queens | 1,000 | 52.5 | 53.2 | 4.76 | 1.8 | 8.18 | 56.4 | 307 | 2.1 |
| Sieve | 3,000 | 99.5 | 55.2 | 19.2 | 1.8 | 19.2 | 75.5 | 298 | 2.5 |
| Storage | 1,000 | 147 | 57.3 | 120 | 2.2 | 17.9 | 590.4 | 743 | 3.7 |
| Towers | 600 | 57.6 | 57.3 | 8.57 | 1.8 | 10.1 | 52.1 | 476 | 2.1 |

Geometric mean of Tody / Java: time 5.00x, peak RSS 0.51x.  
Geometric mean of C++ / Java: time 0.96x, peak RSS 0.02x.  
Geometric mean of Lua / Java: time 34.50x, peak RSS 0.04x.  
Geometric mean of Tody / C++: time 5.19x, peak RSS 23.47x.  
Geometric mean of Java / C++: time 1.04x, peak RSS 46.32x.  
Geometric mean of Lua / C++: time 35.82x, peak RSS 1.76x.
