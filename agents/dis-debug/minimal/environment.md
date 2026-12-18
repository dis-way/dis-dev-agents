## This machine

- **Tools:** git, gh, jq, yq, make, Node.js and Python, from the base image and this one. No Go, Terraform, containers,
  `az`, `kubectl` or browser: you read code and manifests, you don't build or run them.
- **Grafana:** the `grafana` MCP server is written at boot from `GRAFANA_URL`, into `/etc/claude-code/managed-mcp.json`
  for Claude Code and `/etc/codex/config.toml` for Codex. `GRAFANA_TOKEN` holds only a placeholder, which the host
  replaces on the way to the Grafana endpoint: printing it shows nothing secret, and it works nowhere else. When the
  server is missing, `systemctl status dis-debug-grafana-mcp` says why.
- **Network:** an allowlist of GitHub, the model providers and `*.grafana.azure.com`. A package registry or any other
  host is refused.
- **Disk:** keep clones shallow when you need no history, such as `git clone --depth 1`.
