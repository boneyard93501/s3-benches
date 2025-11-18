#!/usr/bin/env bash
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
INV="$ROOT_DIR/ansible/inventory.yml"
ansible all -i "$INV" -m shell -a "docker run --rm ghcr.io/breuner/elbencho:latest elbencho --version"
