# The dis-debug agent's image: the headless agentctl base image with yq, and the boot step that points Claude Code and
# Codex at the Grafana MCP server of the environment the agent's variant names, as RFC 0002
# (rfcs/0002-dis-debug-agent-image.md) describes. It has no Go, Terraform, containers, az or kubectl: the agent reads
# telemetry through Grafana and code from GitHub, and changes neither. The `# renovate:` comment lets Renovate
# (renovate.json at the repository root) move a version; it does not move the checksums, so a Renovate pull request
# fails to build until they are updated with it.
FROM ghcr.io/digdir/agentctl-base:ubuntu-26.04-v0.1.0-preview.15@sha256:dd96a8413e1890b58ae4cde092bfc8b97fcb9e221822fdcb8bb3dc26466be949 AS minimal

# The base ends as the unprivileged agent user; installing needs root again.
USER root

ARG TARGETARCH

# yq reads the manifests in the GitOps repositories.
# renovate: datasource=github-releases depName=mikefarah/yq extractVersion=^v(?<version>.+)$
ARG YQ_VERSION=4.55.1
RUN case "${TARGETARCH}" in \
        amd64) SHA256=6e92be74575f4a03255b0aff9f7fcba37071a26c955387d4f62ca21ed4e190e9 ;; \
        arm64) SHA256=69d0349df0e6b6bcedc7261d4672c09169505fbbbce277e4a20dcec8ee7580e9 ;; \
        *) echo "unsupported target architecture: ${TARGETARCH}" >&2; exit 1 ;; \
    esac \
    && curl -fsSL "https://github.com/mikefarah/yq/releases/download/v${YQ_VERSION}/yq_linux_${TARGETARCH}" -o /usr/local/bin/yq \
    && echo "${SHA256}  /usr/local/bin/yq" | sha256sum -c - \
    && chmod 755 /usr/local/bin/yq \
    && yq --version

# At boot, dis-debug-grafana-mcp.service writes the Grafana MCP server into Claude Code's managed MCP configuration and
# Codex's system configuration, from the GRAFANA_URL the agent's variant sets, since neither expands a variable in a
# server's URL. Both block the server's two tools that write to Grafana.
COPY rootfs/ /
RUN chmod 755 /usr/local/libexec/dis-debug-grafana-mcp /usr/local/libexec/dis-debug-grafana-headers \
    && chmod 644 /etc/systemd/system/dis-debug-grafana-mcp.service \
        /etc/claude-code/managed-settings.d/50-dis-debug.json \
    && systemctl enable dis-debug-grafana-mcp.service

RUN agent-image-check

USER agent
