# The dis-review agent's image: the headless agentctl base image with yq, as RFC 0003
# (rfcs/0003-dis-review-agent-image.md) describes. It has no Go, Terraform, kind, containers, kubectl or linters: the
# agent reads pull requests and the results of their CI runs, and builds, tests and lints nothing. The `# renovate:`
# comment lets Renovate (renovate.json at the repository root) move a version; it does not move the checksums, so a
# Renovate pull request fails to build until they are updated with it.
FROM ghcr.io/digdir/agentctl-base:ubuntu-26.04-v0.1.0-preview.16@sha256:8393038e72171f9f5155bc3dca92d2fce16c997c78fc9b32316806108b674ac8 AS minimal

# The base ends as the unprivileged agent user; installing needs root again.
USER root

ARG TARGETARCH

# yq reads the manifests in the GitOps repositories and the YAML in workflows.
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

RUN agent-image-check

USER agent
