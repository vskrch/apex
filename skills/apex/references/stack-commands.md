# Stack Verification Commands

Load this during Phase 5 (Verify). Use the commands matching your project's stack.
Always discover the real commands from `package.json`, `pyproject.toml`, `Makefile`,
or CI config first — these are fallbacks.

## JavaScript / TypeScript

```bash
npm test && npm run lint && npm run typecheck && npm run build
# Individual
npx eslint . --fix              # ESLint with auto-fix
npx tsc --noEmit                # TypeScript check
npx prettier --write .          # Format
npm run test                    # Jest / Vitest
npx biome ci .                  # Biome (lint + format)
```

## Python

```bash
pytest && ruff check . && mypy .
# Individual
ruff check . --fix              # Ruff lint
ruff format .                   # Ruff format
mypy .                          # Type checking
pytest -v                       # Testing
bandit -r .                     # Security scan
```

## Go

```bash
go test ./... && go vet ./... && staticcheck ./...
# Individual
go test -v -race ./...          # Test with race detector
go vet ./...                    # Vet
staticcheck ./...               # Static analysis
gofmt -w .                      # Format
```

## Rust

```bash
cargo test && cargo clippy && cargo fmt --check
# Individual
cargo clippy --fix              # Clippy lint
cargo fmt --check               # Format check
cargo test                      # Tests
cargo audit                     # Security
```

## Java

```bash
mvn test && mvn checkstyle:check && mvn spotbugs:check
# Individual
mvn checkstyle:check            # Checkstyle
mvn spotbugs:check              # SpotBugs
mvn pmd:check                   # PMD
mvn test                        # JUnit
```

## C / C++

```bash
cmake --build . && cppcheck . && cpplint .
# Individual
cppcheck --enable=all .         # Cppcheck
clang-format -i .               # Format
clang-tidy .                    # Static analysis
```
