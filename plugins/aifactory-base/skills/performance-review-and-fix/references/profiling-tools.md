# Profiling tools by stack

Detect the stack from build files, then pick the lightest tool that answers the question. Prefer tools already installed. Build with optimizations and symbols (or source maps) so profiles map back to source.

| Stack | CPU / wall time | Memory | I/O, network | Build, startup, size |
| --- | --- | --- | --- | --- |
| C / C++ | `perf record`, Valgrind `callgrind`, gprof, Tracy, Google Benchmark | Valgrind `massif`, `heaptrack`, ASan/LSan for leaks | `strace -c`, `ltrace` | `-ftime-trace` (clang), `ninja -d stats`, `bloaty` |
| Python | `cProfile`, `py-spy`, `scalene`, `line_profiler`, `timeit` | `tracemalloc`, `memray`, `scalene` | `strace -c`, query logs, `py-spy --native` | `python -X importtime`, wheel/image size |
| JS / TS, Node | `node --cpu-prof`, `clinic flame`, DevTools Performance | `--heap-prof`, heap snapshots, `process.memoryUsage()` | request timing, HAR, DB query logs | bundler analyzers (`source-map-explorer`, `webpack-bundle-analyzer`, `vite-bundle-visualizer`), build timings, Lighthouse |
| Go | `pprof` (CPU), `go test -bench`, `trace` | `pprof` (heap, allocs) | `trace`, `strace -c` | `go build -x`, binary size with `go tool nm -size` |
| Rust | `cargo flamegraph`, `perf`, `criterion` | `heaptrack`, `dhat`, `valgrind massif` | `strace -c` | `cargo build --timings`, `cargo bloat` |
| JVM | JFR, async-profiler, JMH | JFR allocation events, heap dumps, `jmap` | JFR, DB slow-query logs | Gradle/Maven build scans, jar size |
| Any / unknown | `time`, `/usr/bin/time -v`, `hyperfine`, `perf stat` | `/usr/bin/time -v` (max RSS), `/proc/<pid>/status` | `strace -c -f` | wall-clock timing of the build and cold start |

## Notes

- Use `hyperfine` or the language's benchmark harness for repeated, warmed measurements instead of hand-rolled loops.
- Sampling profilers distort less than instrumenting ones; use instrumentation only for exact counts.
- Memory: separate **peak** (what limits the machine) from **churn** (allocation rate, which costs CPU). Fix whichever the goal names.
- Profile the same workload you benchmark, and re-profile after each fix: the ranking changes once the top item shrinks.
- For databases and services, count round trips and query shapes before micro-tuning code.
