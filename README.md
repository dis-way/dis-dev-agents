# dis-dev-agents

Ready-to-run [agentctl](https://github.com/digdir/digdir-agents/tree/main/agentctl) agents for the team developing DIS.

> The `dis-dev` agent is not built yet. This README is the brief to build it from.
> [RFC 0001](rfcs/0001-dis-dev-agent-image.md) has the full design and the reasons for it. Build the agent when the RFC is
> accepted.

## Build the agent

Run the agent builder on a checkout of this repository, and point it at this README and the RFC:

```sh
agentctl claude login
agentctl new .
```

## Brief for `agentctl new`

Treat these as decided, and ask only about what is missing or turns out to be wrong.

**Role.** `dis-dev` is the team's developer agent for the DIS platform: Go operators and services, Terraform modules,
Flux and kustomize manifests, and the console UI. Put it in `agents/dis-dev/` with a `minimal` stage only, and a
workflow that publishes the image to GHCR for amd64 and arm64.

**Image.** Build on the headless `agentctl-base` image and add:

| Area | Tools |
| --- | --- |
| Go | Go 1.27.5, kubebuilder 4.16.0, govulncheck |
| Kubernetes | The `containers` feature (Podman), kind, kubectl, kustomize 5.8.1, dyff 1.11.2, kubeconform |
| Terraform | Terraform 1.16.6, terraform-docs 0.22.0, tflint |
| UI | Bun |
| Scanning and workflows | Trivy, actionlint |

- Use the latest stable Go release. It builds modules that ask for an older version.
- Pin every version and verify its checksum. Use the latest stable release where none is given, and let Renovate update
  them.
- Set `KIND_EXPERIMENTAL_PROVIDER=podman`.
- Leave `golangci-lint`, `controller-gen` and `setup-envtest` to each service's Makefile, which pins its own. Only
  pre-warm Go caches for them, outside `/home/agent`.
- Leave out Azure tools, a browser, k6, jsonnet, goreleaser, Pi and `agentctl`.

**Manifest.** 4 CPUs, 8 GiB memory and a 60 GiB disk. Claude Code by default and Codex optional. Mediated network
allowing all except `metadata.google.internal`. GitHub login `dis-dev`, and no other secrets. Clone nothing at boot.
Include the `nested`, `nested-build` and `worktree` variants, and have Git ignore other `agent.*.yaml` files and
`*.mine.md`.

**Agent instructions.** Include the [repositories](#repositories) below and these rules:

- Clone a repository only when the task needs it, and read its `AGENTS.md` first.
- Before pushing, run the changed component's own CI checks, then the
  [scans](rfcs/0001-dis-dev-agent-image.md#checks-before-pushing) that apply.
- Open draft pull requests. Never merge, push to `main`, or create tags. Give changes to workflow files, and changes
  to repositories that the app is not installed on, to the developer as a patch.
- In the pull request, say what ran, what did not and why. Changes to how an operator behaves should include its kind
  tests. If the sandbox makes kind fail, report that and carry on.
- There is no Azure or cluster access. Read Terraform plans from CI with `gh`.
- If GitHub rejects the token, commit locally and ask the developer to sign in again.
- Never copy anything from a private repository into public code, commits, issues or pull requests.

**Try it.** In a nested agent, run each of these and report what passed:

| Where | What |
| --- | --- |
| `altinn-platform/services/dis-pgsql-operator` | `make run-checks-ci`, then `make test-e2e-kind-ci` |
| `altinn-platform/services/dis-console-ui` | `make install check` |
| `terraform-azurerm-dis-modules` | `terraform fmt -check -recursive modules/`, `./generate-docs.sh`, and `init -backend=false` with `validate` in one module |
| `gitops-manifests` | `kustomize build` of one directory under `oci/`, compared with `main` using dyff |
| Any service with a Dockerfile | Build the image and scan it with Trivy |

The kind test is a soft gate: record a failure, but don't let it block the image. It may need more memory than the
usual `nested` size.

## Repositories

| Repository | What it is for |
| --- | --- |
| [Altinn/altinn-platform](https://github.com/Altinn/altinn-platform) | Operators and services in `services/`, infrastructure in `infrastructure/`, shared GitHub Actions in `actions/`, `disctl` in `tools/` |
| [dis-way/gitops-manifests](https://github.com/dis-way/gitops-manifests) | Manifests that deploy DIS resources, under `oci/` |
| [dis-way/terraform-azurerm-dis-modules](https://github.com/dis-way/terraform-azurerm-dis-modules) | Terraform modules for the platform |
| [dis-way/actions](https://github.com/dis-way/actions) | GitHub Actions for managing DIS resources |
| [dis-way/dis-dev-agents](https://github.com/dis-way/dis-dev-agents) | This repository |

## Run the agent

This works once the agent is built and its image is published. You need the client ID of the team's GitHub App, and an
agentctl that can sign in to it. That is any release after `0.1.0-preview.15`. Until there is one, build and install
agentctl from source:

```sh
git clone https://github.com/digdir/digdir-agents.git
cd digdir-agents
make user-install
```

This needs a Rust toolchain, and replaces the agentctl you have installed. `make help` lists what each target needs.

Then, from this repository:

```sh
agentctl claude login
agentctl github login dis-dev --app --client-id CLIENT_ID
agentctl apply -f agents/dis-dev/minimal/agent.yaml --wait
```

Sign in to GitHub as yourself. The agent reaches only what both you and the app can, and its commits and pull requests
carry your name. The login lasts 8 hours, so run the `github login` command again when it expires.

### Use a checkout you already have

Create `agents/dis-dev/minimal/agent.mine.yaml`, which Git ignores, and add `--variant mine` to the `apply` command. The
agent works directly on your files:

```yaml
apiVersion: agents.platform/v1alpha1
kind: AgentVariant
extends: agent.yaml

metadata:
  name: dis-dev-mine

spec:
  sandbox:
    mounts:
      - type: bind
        source: ../../../../altinn-platform # relative to this file
        target: /home/agent/code/altinn-platform
        readOnly: false
```

### Optional: the private platform map

A private repository with a complete map of the DIS platform is planned. If you have access to it, describe it in a file
that Git ignores, such as `agents/dis-dev/minimal/platform-map.mine.md`, and add that to your variant:

```yaml
spec:
  instructions:
    - source: platform-map.mine.md
```

In the file, give the repository's name and tell the agent to clone it and read it first. The GitHub App must be
installed on that repository too. Keep its name out of this public repository. Without the map, the agent works as
usual.
