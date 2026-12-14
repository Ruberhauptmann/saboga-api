#!/bin/bash
set -euo pipefail

current_version=$(uv run python -c 'import tomllib; print(tomllib.load(open("pyproject.toml", "rb"))["project"]["version"])')

docker pull ghcr.io/ruberhauptmann/saboga-api:latest
registry_version=$(docker image inspect ghcr.io/ruberhauptmann/saboga-api:latest | jq -r '.[0].Config.Labels."org.opencontainers.image.version" // empty')

if [[ -z "$registry_version" ]]; then
  echo "Latest image has no version label! Cannot verify the bump."
  exit 1
fi

# Tolerate v-prefixed release tags.
registry_version="${registry_version#v}"

if [[ "$current_version" != "$registry_version" ]]; then
  echo "Version is bumped! ($current_version != $registry_version)"
  exit 0
else
  echo "Bump package version! (pyproject is still $current_version, image already $registry_version)"
  exit 1
fi
