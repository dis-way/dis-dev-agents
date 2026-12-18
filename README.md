# dis-dev-agents

Ready-to-run [agentctl](https://github.com/digdir/digdir-agents/tree/main/agentctl) agents for the team developing DIS.

| Agent | What it does | Definition |
| --- | --- | --- |
| `dis-dev` | The team's developer agent: Go operators and services, Terraform modules, Flux and kustomize manifests, and the console UI | [`agents/dis-dev/`](agents/dis-dev/) |
| `dis-debug` | A read-only agent that examines problems in the dev, AT and TT environments through Grafana, and reports what it finds | [`agents/dis-debug/`](agents/dis-debug/) |

[RFC 0001](rfcs/0001-dis-dev-agent-image.md) has the design of `dis-dev` and the reasons for it. To use it, see
[run the agent](#run-the-agent). [RFC 0002](rfcs/0002-dis-debug-agent-image.md) has the design of `dis-debug`, and
[the `dis-debug` agent](#the-dis-debug-agent) how to use it.

## Change the agent

The definition is in [`agents/dis-dev/`](agents/dis-dev/). [`dis-dev-image.yml`](.github/workflows/dis-dev-image.yml)
publishes its image to `ghcr.io/dis-way/dis-dev-agents/dis-dev-minimal` for amd64 and arm64 when the `Dockerfile`
changes on `main`. Instructions and skills are not in the image, so a change to them reaches an agent on the next
`agentctl apply`. A new image reaches an agent only when it is deleted and applied again.

To change the definition, or bring it up to a later agentctl, run the agent builder on a checkout of this repository:

```sh
agentctl claude login
agentctl update .
```

## Brief for `agentctl new`

The agent was built from this brief. Keep it in step with the definition, so the agent builder can work from it
again. Treat these as decided, and ask only about what is missing or turns out to be wrong.

**Role.** `dis-dev` is the team's developer agent for the DIS platform: Go operators and services, Terraform modules,
Flux and kustomize manifests, and the console UI. Put it in `agents/dis-dev/` with a `minimal` stage only, and a
workflow that publishes the image to GHCR for amd64 and arm64.

**Image.** Build on the headless `agentctl-base` image and add:

| Area | Tools |
| --- | --- |
| Go | Go 1.27.5, kubebuilder 4.16.0, govulncheck |
| Kubernetes | The `containers` feature (Podman), kind, kubectl, kustomize 5.8.1, dyff 1.11.2, kubeconform |
| Terraform | Terraform 1.17.3, terraform-docs 0.22.0, tflint |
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

This works once CI has published the image from `main`. You need the client ID of the team's GitHub App, and an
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

To try a change to the `Dockerfile` before CI publishes it, apply `agents/dis-dev/minimal/agent.nested-build.yaml`
instead. It builds the image on your machine, which needs Docker, and runs at a smaller size, too small for the
operators' checks or kind.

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

## The `dis-debug` agent

`dis-debug` examines problems in a live environment for the team that operates DIS. It reads metrics, logs and traces
through the MCP server of the environment's Azure Managed Grafana, compares them with the code and manifests, and gives
a report in the session: a timeline, the evidence with links to Grafana, a probable cause and a proposed fix. It
changes nothing, and it writes nothing to GitHub. A person, or `dis-dev`, makes the fix.

Its definition is in [`agents/dis-debug/`](agents/dis-debug/), and
[`dis-debug-image.yml`](.github/workflows/dis-debug-image.yml) publishes its image to
`ghcr.io/dis-way/dis-dev-agents/dis-debug-minimal` in the same way as `dis-dev`'s.

### Run it for an environment

The Grafana endpoints stay out of this public repository, so each developer keeps a variant per environment of their
own, which Git ignores. For AT, with its endpoint from the team:

1. A Grafana service account token for AT, with the Viewer role, that expires in at most 8 hours. Store it on your
   machine, bound to the AT endpoint's host, so it reaches no other:

   ```sh
   agentctl secret set dis-debug-grafana-at --hosts <name>.<region>.grafana.azure.com
   ```

   When it expires, run the same command with a new token. The running agent gets it at once.

2. `agents/dis-debug/minimal/agent.at.yaml`:

   ```yaml
   apiVersion: agents.platform/v1alpha1
   kind: AgentVariant
   extends: agent.yaml

   metadata:
     name: dis-debug-at

   spec:
     environment:
       - name: GRAFANA_URL
         value: https://<name>.<region>.grafana.azure.com
     secrets:
       - environment: GRAFANA_TOKEN
         name: dis-debug-grafana-at
   ```

3. Start it:

   ```sh
   agentctl claude login
   agentctl github login dis-debug --app --client-id CLIENT_ID
   cd agents/dis-debug/minimal
   agentctl apply --variant at --wait
   ```

Each environment is an agent of its own, `dis-debug-dev`, `dis-debug-at` and `dis-debug-tt`, so a session reaches only
the Grafana of its environment. The token stays on your machine: the agent sees only a placeholder, which the host
replaces on the way to the endpoint. Production is not supported until a privacy review approves it.

`agent.yaml` lets the agent reach any `*.grafana.azure.com` host, since it can name none of ours. The token still goes
only to your endpoint. To let the agent reach only your endpoint too, restate `spec.network.allow` from `agent.yaml` in
your variant, with your endpoint's host in place of `*.grafana.azure.com`. A changed list takes deleting the agent and
applying it again.

### Brief for `agentctl new`

The agent was built from this brief and [RFC 0002](rfcs/0002-dis-debug-agent-image.md). Keep it in step with the
definition.

**Role.** `dis-debug` is the team's read-only debug agent: it reads telemetry through the AMG MCP server of one
environment and reports a timeline, evidence with Grafana links, a probable cause and a proposed fix in the session. Put
it in `agents/dis-debug/` with a `minimal` stage only, and a workflow that publishes the image to GHCR for amd64 and
arm64.

**Image.** The headless `agentctl-base` image, with `yq`, pinned and checksum-checked. No Go, Terraform, containers,
`az`, `kubectl`, browser or `agentctl`. A boot unit writes the Grafana MCP server from `GRAFANA_URL` into Claude Code's
managed MCP configuration and Codex's `/etc/codex/config.toml`, since neither expands a variable in a server's URL, and
both block `amgmcp_dashboard_update` and `amgmcp_alert_update`.

**Manifest.** 2 CPUs, 4 GiB memory and a 20 GiB disk. Claude Code by default and Codex optional. GitHub login
`dis-debug`. The secret `GRAFANA_TOKEN`, whose name a developer's variant sets per environment. A mediated network that
allows only GitHub, the harnesses' model providers and `*.grafana.azure.com`, and denies `metadata.google.internal`.
No endpoint in the repository: developers keep a variant per environment that Git ignores. Include the `nested` and
`nested-build` variants.

**Agent instructions.** The rules of RFC 0002: read only, in Grafana and on GitHub; one environment; no Azure or cluster
access; no personal data from telemetry in the output, only summaries with queries and Grafana links; no telemetry in
files; ask for a new token on 401. An `investigate` skill with the loop from symptom to report and PromQL, KQL and
LogQL starting points.

**Try it.** In a nested agent: the image builds, the boot unit writes both harnesses' configurations, the token's
placeholder is replaced at its host only, the allowlist refuses other hosts, the write tools are blocked, and a session
loads the instructions and the skill. With a real endpoint and token: the MCP query tools work with the Viewer role.
