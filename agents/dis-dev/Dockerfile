# The dis-dev agent's image: the headless agentctl base image with the tools to build, test and check the DIS
# repositories, as RFC 0001 (rfcs/0001-dis-dev-agent-image.md) lists them. Each tool is pinned and its download
# checked against a checksum. The `# renovate:` comments let Renovate (renovate.json at the repository root) move a
# version; it does not move the checksums, so a Renovate pull request fails to build until they are updated with it.
FROM ghcr.io/digdir/agentctl-base:ubuntu-26.04-v0.1.0-preview.16@sha256:8393038e72171f9f5155bc3dca92d2fce16c997c78fc9b32316806108b674ac8 AS minimal

# The base ends as the unprivileged agent user; installing needs root again.
USER root

# Claude Code, newer than the version the base image pins (the version agentd's adapter is tested with). npm checks the
# package against the registry's integrity hash. Drop this step once a base image ships this version or a later one.
# renovate: datasource=npm depName=@anthropic-ai/claude-code
ARG CLAUDE_CODE_VERSION=2.1.357
RUN if [ -r /run/agent/tls/ca-bundle.pem ]; then export NODE_EXTRA_CA_CERTS=/run/agent/tls/ca-bundle.pem; fi \
    && npm install --global --prefix /usr/local --allow-scripts=@anthropic-ai/claude-code \
        "@anthropic-ai/claude-code@${CLAUDE_CODE_VERSION}" \
    && scratch="$(mktemp -d)" \
    && test "$(HOME="${scratch}" TMPDIR="${scratch}" claude --version)" = "${CLAUDE_CODE_VERSION} (Claude Code)" \
    && rm -rf "${scratch}" "${HOME}/.npm"

# unzip unpacks Terraform, tflint and Bun.
RUN apt-get update \
    && apt-get install --yes --no-install-recommends unzip \
    && rm -rf /var/lib/apt/lists/*

# Podman, for container images and for the kind clusters of the operators' end-to-end tests.
RUN agent-feature install containers

ARG TARGETARCH

# Go: the latest stable release. It builds modules that ask for an older version.
# renovate: datasource=golang-version depName=go
ARG GO_VERSION=1.27.5
RUN case "${TARGETARCH}" in \
        amd64) SHA256=174b28eaedab04ef98bf14ee72d24122d14f66fcde618c76028b61d9f88fff91 ;; \
        arm64) SHA256=6646f0fca41f88090aef3ebbfc2b93a80b33c329f16f8a140302809eea0ebbdb ;; \
        *) echo "unsupported target architecture: ${TARGETARCH}" >&2; exit 1 ;; \
    esac \
    && curl -fsSL "https://go.dev/dl/go${GO_VERSION}.linux-${TARGETARCH}.tar.gz" -o /tmp/go.tar.gz \
    && echo "${SHA256}  /tmp/go.tar.gz" | sha256sum -c - \
    && tar -xzf /tmp/go.tar.gz -C /usr/local \
    && rm /tmp/go.tar.gz

# Go's module and build caches live outside /home/agent, which agentd overwrites with the home overlay, and belong to
# the agent user, so the caches filled below are the ones the agent uses. GOTOOLCHAIN=local keeps a module that names a
# newer toolchain from downloading one behind the agent's back; it fails instead, and the image needs a newer Go.
ENV GOPATH=/opt/go
ENV GOCACHE=/opt/go/cache
ENV GOTOOLCHAIN=local
ENV PATH=/opt/go/bin:/usr/local/go/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

# kind runs its nodes with Podman.
ENV KIND_EXPERIMENTAL_PROVIDER=podman

# renovate: datasource=github-releases depName=kubernetes-sigs/kubebuilder extractVersion=^v(?<version>.+)$
ARG KUBEBUILDER_VERSION=4.16.0
# renovate: datasource=github-releases depName=kubernetes-sigs/kind extractVersion=^v(?<version>.+)$
ARG KIND_VERSION=0.33.0
# kubectl follows the Kubernetes version of kind's default node image, so it is within the supported skew.
ARG KUBECTL_VERSION=1.37.4
# renovate: datasource=github-releases depName=kubernetes-sigs/kustomize extractVersion=^kustomize/v(?<version>.+)$
ARG KUSTOMIZE_VERSION=5.8.3
# renovate: datasource=github-releases depName=homeport/dyff extractVersion=^v(?<version>.+)$
ARG DYFF_VERSION=1.12.0
# renovate: datasource=github-releases depName=yannh/kubeconform extractVersion=^v(?<version>.+)$
ARG KUBECONFORM_VERSION=0.8.0

RUN case "${TARGETARCH}" in \
        amd64) \
            KUBEBUILDER_SHA256=539984e58832044f2326b1bb940c1eaf784f1849e65d06d3a4a4a8b5dfac7ca7; \
            KIND_SHA256=aee6151561422756b764a4ae28e7f44cda5af5a9eead3cc9985112b1de8d8e0d; \
            KUBECTL_SHA256=dbb78632a3ce9f64c5dbe98bf4200d3063ef67f806745cdf95caf0e1497f4ca8; \
            KUSTOMIZE_SHA256=cb9e31198d3f63b44848bd0afc4c8efc56e6cfef9c93a4a39a211940e6decd61; \
            DYFF_SHA256=50b43017a7474c2216694d0b5387439488a1d3c2b5eefe1674cd0e5c18bc0316; \
            KUBECONFORM_SHA256=9bc2bffbf71f261128533edaf912153948b7ff238f9a531ae6d34466ec287883 ;; \
        arm64) \
            KUBEBUILDER_SHA256=6833432c8faab62d2ca6b583f32c88b0a3d1b7264562739c202084c996a55845; \
            KIND_SHA256=20022bee6cfcd5086cb7234d218e3454e6090022f2a8f55d1fa7fcf42c3867a2; \
            KUBECTL_SHA256=266da77a984d697e61062c7e37ddfee81b95804913ea7e564a9188a04784d871; \
            KUSTOMIZE_SHA256=9867b76482cfc6d25b546abc1d2b5a32bd137505aba640649b4b378f64f6d68f; \
            DYFF_SHA256=c9710f57940306abc1e34e2bf1a1ba94e6a92c543cde4e5dfaea169ded06e832; \
            KUBECONFORM_SHA256=1f53fc8e81258197a35e8603054162a5af1de8c5af13746c71ab680d9534ed87 ;; \
        *) echo "unsupported target architecture: ${TARGETARCH}" >&2; exit 1 ;; \
    esac \
    && cd /tmp \
    && curl -fsSL -o kubebuilder \
        "https://github.com/kubernetes-sigs/kubebuilder/releases/download/v${KUBEBUILDER_VERSION}/kubebuilder_linux_${TARGETARCH}" \
    && echo "${KUBEBUILDER_SHA256}  kubebuilder" | sha256sum -c - \
    && install -m 0755 kubebuilder /usr/local/bin/kubebuilder \
    && curl -fsSL -o kind \
        "https://github.com/kubernetes-sigs/kind/releases/download/v${KIND_VERSION}/kind-linux-${TARGETARCH}" \
    && echo "${KIND_SHA256}  kind" | sha256sum -c - \
    && install -m 0755 kind /usr/local/bin/kind \
    && curl -fsSL -o kubectl "https://dl.k8s.io/release/v${KUBECTL_VERSION}/bin/linux/${TARGETARCH}/kubectl" \
    && echo "${KUBECTL_SHA256}  kubectl" | sha256sum -c - \
    && install -m 0755 kubectl /usr/local/bin/kubectl \
    && curl -fsSL -o kustomize.tar.gz \
        "https://github.com/kubernetes-sigs/kustomize/releases/download/kustomize%2Fv${KUSTOMIZE_VERSION}/kustomize_v${KUSTOMIZE_VERSION}_linux_${TARGETARCH}.tar.gz" \
    && echo "${KUSTOMIZE_SHA256}  kustomize.tar.gz" | sha256sum -c - \
    && tar -xzf kustomize.tar.gz -C /usr/local/bin kustomize \
    && curl -fsSL -o dyff.tar.gz \
        "https://github.com/homeport/dyff/releases/download/v${DYFF_VERSION}/dyff_${DYFF_VERSION}_linux_${TARGETARCH}.tar.gz" \
    && echo "${DYFF_SHA256}  dyff.tar.gz" | sha256sum -c - \
    && tar -xzf dyff.tar.gz -C /usr/local/bin dyff \
    && curl -fsSL -o kubeconform.tar.gz \
        "https://github.com/yannh/kubeconform/releases/download/v${KUBECONFORM_VERSION}/kubeconform-linux-${TARGETARCH}.tar.gz" \
    && echo "${KUBECONFORM_SHA256}  kubeconform.tar.gz" | sha256sum -c - \
    && tar -xzf kubeconform.tar.gz -C /usr/local/bin kubeconform \
    && rm -f kubebuilder kind kubectl kustomize.tar.gz dyff.tar.gz kubeconform.tar.gz \
    && chown root:root /usr/local/bin/*

# renovate: datasource=github-releases depName=hashicorp/terraform extractVersion=^v(?<version>.+)$
ARG TERRAFORM_VERSION=1.17.3
# The version terraform-azurerm-dis-modules' CI pins.
# renovate: datasource=github-releases depName=terraform-docs/terraform-docs extractVersion=^v(?<version>.+)$
ARG TERRAFORM_DOCS_VERSION=0.25.1
# renovate: datasource=github-releases depName=terraform-linters/tflint extractVersion=^v(?<version>.+)$
ARG TFLINT_VERSION=0.66.0

RUN case "${TARGETARCH}" in \
        amd64) \
            TERRAFORM_SHA256=c020da3e2b9e6ab1484119034bfe4233aa2b1669fc10e2455edded020ccd0510; \
            TERRAFORM_DOCS_SHA256=246f1a3211c9dbbed4c4af82b856dbd40acda78816ac8cdb5203c2869b659c76; \
            TFLINT_SHA256=22be11cadc25cd02401e94c0ccc91aa63467debb8485c2a755d98f4c0a9d1e2e ;; \
        arm64) \
            TERRAFORM_SHA256=f776c79bfd8ab9c2ddef36a2a2c27b8b44f9cd0ab56f7e6ce1e39e5884a985db; \
            TERRAFORM_DOCS_SHA256=a5b4b1ae887138fe1c617fe4e1aea272511d9a7ffc2cf98b0a2aacd87b348b56; \
            TFLINT_SHA256=1105a0a5ddee7cdac7957a3475571a946b839192ea1bc0c722c6c4686001067e ;; \
        *) echo "unsupported target architecture: ${TARGETARCH}" >&2; exit 1 ;; \
    esac \
    && cd /tmp \
    && curl -fsSL -o terraform.zip \
        "https://releases.hashicorp.com/terraform/${TERRAFORM_VERSION}/terraform_${TERRAFORM_VERSION}_linux_${TARGETARCH}.zip" \
    && echo "${TERRAFORM_SHA256}  terraform.zip" | sha256sum -c - \
    && unzip -o -q terraform.zip terraform -d /usr/local/bin \
    && curl -fsSL -o terraform-docs.tar.gz \
        "https://github.com/terraform-docs/terraform-docs/releases/download/v${TERRAFORM_DOCS_VERSION}/terraform-docs-v${TERRAFORM_DOCS_VERSION}-linux-${TARGETARCH}.tar.gz" \
    && echo "${TERRAFORM_DOCS_SHA256}  terraform-docs.tar.gz" | sha256sum -c - \
    && tar -xzf terraform-docs.tar.gz -C /usr/local/bin terraform-docs \
    && curl -fsSL -o tflint.zip \
        "https://github.com/terraform-linters/tflint/releases/download/v${TFLINT_VERSION}/tflint_linux_${TARGETARCH}.zip" \
    && echo "${TFLINT_SHA256}  tflint.zip" | sha256sum -c - \
    && unzip -o -q tflint.zip tflint -d /usr/local/bin \
    && rm -f terraform.zip terraform-docs.tar.gz tflint.zip \
    && chown root:root /usr/local/bin/*

# renovate: datasource=github-releases depName=oven-sh/bun extractVersion=^bun-v(?<version>.+)$
ARG BUN_VERSION=1.5.0
# renovate: datasource=github-releases depName=aquasecurity/trivy extractVersion=^v(?<version>.+)$
ARG TRIVY_VERSION=0.77.0
# renovate: datasource=github-releases depName=rhysd/actionlint extractVersion=^v(?<version>.+)$
ARG ACTIONLINT_VERSION=1.7.12

RUN case "${TARGETARCH}" in \
        amd64) BUN_ARCH=x64; TRIVY_ARCH=64bit; \
            BUN_SHA256=a88270d43012c3dd0bf41f1977af753851c383b179c889ae1dba822c43533b8e; \
            TRIVY_SHA256=c9504e6ff8184b91e8e7266c84ad8538f76347f1e5488e07cb083855883cd9a6; \
            ACTIONLINT_SHA256=8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8 ;; \
        arm64) BUN_ARCH=aarch64; TRIVY_ARCH=ARM64; \
            BUN_SHA256=24f0230bcb70747cf48920197a22ba4e057d67636381a3a764b6a77f7062f159; \
            TRIVY_SHA256=fd74c0251b136a68532f1cdbe38c3a52c2da1b4f11b0b81f643babfbc36ca595; \
            ACTIONLINT_SHA256=325e971b6ba9bfa504672e29be93c24981eeb1c07576d730e9f7c8805afff0c6 ;; \
        *) echo "unsupported target architecture: ${TARGETARCH}" >&2; exit 1 ;; \
    esac \
    && cd /tmp \
    && curl -fsSL -o bun.zip \
        "https://github.com/oven-sh/bun/releases/download/bun-v${BUN_VERSION}/bun-linux-${BUN_ARCH}.zip" \
    && echo "${BUN_SHA256}  bun.zip" | sha256sum -c - \
    && unzip -q bun.zip \
    && install -m 0755 "bun-linux-${BUN_ARCH}/bun" /usr/local/bin/bun \
    && ln -sf bun /usr/local/bin/bunx \
    && curl -fsSL -o trivy.tar.gz \
        "https://github.com/aquasecurity/trivy/releases/download/v${TRIVY_VERSION}/trivy_${TRIVY_VERSION}_Linux-${TRIVY_ARCH}.tar.gz" \
    && echo "${TRIVY_SHA256}  trivy.tar.gz" | sha256sum -c - \
    && tar -xzf trivy.tar.gz -C /usr/local/bin trivy \
    && curl -fsSL -o actionlint.tar.gz \
        "https://github.com/rhysd/actionlint/releases/download/v${ACTIONLINT_VERSION}/actionlint_${ACTIONLINT_VERSION}_linux_${TARGETARCH}.tar.gz" \
    && echo "${ACTIONLINT_SHA256}  actionlint.tar.gz" | sha256sum -c - \
    && tar -xzf actionlint.tar.gz -C /usr/local/bin actionlint \
    && rm -rf bun.zip "bun-linux-${BUN_ARCH}" trivy.tar.gz actionlint.tar.gz \
    && chown root:root /usr/local/bin/*

# govulncheck, and Go's caches warmed for the tools each service's Makefile installs at its own pinned version into
# its bin/: the versions most of altinn-platform's services pin today. The Go module proxy's checksum database checks
# what these download. A Makefile that pins another version still works, only slower the first time.
# renovate: datasource=go depName=golang.org/x/vuln
ARG GOVULNCHECK_VERSION=v1.11.0
ARG CONTROLLER_TOOLS_VERSION=v0.22.0
ARG GOLANGCI_LINT_VERSION=v2.15.0
# setup-envtest is installed from a controller-runtime release branch, as the Makefiles do.
ARG ENVTEST_VERSION=release-0.25
RUN if [ -r /run/agent/tls/ca-bundle.pem ]; then export SSL_CERT_FILE=/run/agent/tls/ca-bundle.pem; fi \
    && mkdir -p /opt/go \
    && GOBIN=/usr/local/bin go install "golang.org/x/vuln/cmd/govulncheck@${GOVULNCHECK_VERSION}" \
    && GOBIN=/tmp/warm go install "sigs.k8s.io/controller-tools/cmd/controller-gen@${CONTROLLER_TOOLS_VERSION}" \
    && GOBIN=/tmp/warm go install "github.com/golangci/golangci-lint/v2/cmd/golangci-lint@${GOLANGCI_LINT_VERSION}" \
    && GOBIN=/tmp/warm go install "sigs.k8s.io/controller-runtime/tools/setup-envtest@${ENVTEST_VERSION}" \
    && rm -rf /tmp/warm "${HOME}/.config/go" \
    && chown -R agent:agent /opt/go

# Check every tool runs.
RUN go version \
    && govulncheck -version \
    && kubebuilder version \
    && kind version \
    && kubectl version --client \
    && kustomize version \
    && dyff version \
    && kubeconform -v \
    && terraform version \
    && terraform-docs version \
    && tflint --version \
    && bun --version \
    && trivy --version \
    && actionlint --version \
    && rm -rf "${HOME}/.terraform.d" "${HOME}/.config/go" "${HOME}/.cache/goimports" "${HOME}/.cache/tflint" \
    && rmdir --ignore-fail-on-non-empty "${HOME}/.config" "${HOME}/.cache"

RUN agent-image-check

USER agent
