# Stacks

Discover the real commands first: `package.json` scripts, `pyproject.toml`, `Makefile`, `justfile`, CI config. These are fallbacks.

| Stack | Test | Lint and format | Types | Build |
|---|---|---|---|---|
| JS/TS | `npm test` | `npx eslint .` · `npx biome ci .` · `npx prettier --check .` | `npx tsc --noEmit` | `npm run build` |
| Python | `pytest -q` | `ruff check .` · `ruff format --check .` | `mypy .` or `pyright` | `python -m build` |
| Go | `go test -race ./...` | `go vet ./...` · `staticcheck ./...` · `gofmt -l .` | compiler | `go build ./...` |
| Rust | `cargo test` | `cargo clippy -- -D warnings` · `cargo fmt --check` | compiler | `cargo build` |
| Java/Kotlin | `./gradlew test` or `mvn test` | `./gradlew check` or `mvn checkstyle:check spotbugs:check` | compiler | `./gradlew build` or `mvn package` |
| Swift | `swift test` | `swiftlint --strict` | compiler | `swift build` |
| C/C++ | `ctest --test-dir build` | `clang-tidy` · `clang-format --dry-run -Werror` | compiler | `cmake --build build` |
| Shell | `bats test` | `shellcheck` | — | — |

Security scans when relevant: `npm audit`, `pip-audit`, `bandit -r .`, `govulncheck ./...`, `cargo audit`.
