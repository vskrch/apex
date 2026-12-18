#!/bin/bash
set -euo pipefail
cp -R "$(dirname "$0")/fixture/." .
git init -q
git add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm "initial"
