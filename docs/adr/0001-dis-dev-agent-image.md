# ADR 0001: The `dis-dev` agent and its development image

- Status: Accepted
- Date: 2026-12-16

## Context

The DIS team works in the [dis-way](https://github.com/dis-way) organization and in
[Altinn/altinn-platform](https://github.com/Altinn/altinn-platform). We want an agent, run with
[agentctl](https://github.com/digdir/digdir-agents/tree/main/agentctl), that can build, test and check changes there
the way a teammate would. This ADR settles what its image contains and what it may do. The [README](../../README.md)
is the short brief `agentctl new` builds it from.

The tools were chosen from the public repositories' Makefiles, `go.mod` files and CI workflows on 2026-12-16:

- `altinn-platform` has 14 Go modules, including 8 kubebuilder operators, and a TypeScript UI. Its Makefiles mostly
  default to Podman.
- `gitops-manifests` is about 570 YAML files. Its pull request check builds them with kustomize and compares the
  output with dyff.
- `terraform-azurerm-dis-modules` checks `terraform fmt`, `terraform validate` and that terraform-docs output is
  current.

## Decision

### One agent, one headless image

`dis-dev` covers Go operators, Terraform, GitOps manifests and the console UI, since one task often spans several of
them. The definition lives here in `agents/dis-dev/`, with a `minimal` stage only. It builds on the headless
`ghcr.io/digdir/agentctl-base` image with its `containers` feature. CI publishes it to GHCR for amd64 and arm64.

### Tools

The base image already has git, gh, make, jq, shellcheck, Node.js and Python.

| Tool | Version on 2026-12-16 | Why |
| --- | --- | --- |
| Go | 1.26.3 | The highest version any `go.mod` asks for |
| kubebuilder | 4.16.0 | Scaffolded 6 of the 8 operators. The other 2 used 4.10.1 |
| Podman | base image feature | Image builds, and the nodes kind runs |
| kind, kubectl | Not pinned in the files read | The Makefiles expect both to be installed |
| kustomize | 5.8.1 | Manifest builds outside the operators |
| dyff | 1.11.2 | The comparison in the `gitops-manifests` check |
| Terraform | 1.16.6 | The only exact version found. Includes `terraform fmt` |
| terraform-docs | 0.22.0 | CI fails when a module's README is out of date |
| Bun | CI uses `latest` | Every check in `dis-console-ui` |
| Trivy | Not pinned in the files read | Image scan before pushing |
| govulncheck | `latest` in the one Makefile that has it | Go vulnerability check before pushing |
| actionlint, tflint, kubeconform | New to these repositories | Advisory checks of workflows, Terraform and manifests |

Where no version is given, pin the latest stable release when the image is built.

### The repository's version wins

- `golangci-lint`, `controller-gen`, `setup-envtest` and the operators' `kustomize` come from each service's Makefile,
  which installs its own pinned version into `bin/`. Some services also build `golangci-lint` with plugins. The image
  only pre-warms Go caches for them, outside `/home/agent`.
- Every tool the image installs has a pinned version and a verified checksum. Renovate updates them.

### Checks before pushing

- **The component's own CI checks** run locally first.
- **Trivy** runs when a change touches a Dockerfile or an image's dependencies, with CI's settings: `CRITICAL` and
  `HIGH`, fixable only, OS and library packages, and the service's `.trivyignore`. The agent fixes what its change
  introduced before pushing. It never adds to `.trivyignore` without asking.
- **govulncheck** runs on each Go module the agent changes. It fixes what its change introduced and reports the rest.
- **actionlint, tflint and kubeconform** are advisory. The agent reports findings only on lines it changed, and never
  reformats unrelated code.

These are instructions to the agent, not Git hooks.

### kind is a soft gate

Building the image includes trying `make test-e2e-kind-ci` in `services/dis-pgsql-operator` inside an agent sandbox.
The result is recorded, but a failure does not block the image. agentctl's changelog shows kind has run in a sandbox,
but we have not tried our own tests there.

Keep kube-proxy in iptables mode. The sandbox kernel is built without `NFT_NUMGEN`, which nftables mode uses to
balance between endpoints. Fix missing kernel options in [libkrunfw](https://github.com/digdir/libkrunfw). Make this a
hard gate once the tests pass reliably.

### No Azure or cluster access

The image has no `az` or `kubelogin`, and the agent gets no Azure credentials. It can run `terraform init
-backend=false`, `fmt` and `validate`, but not plan against real state. CI plans on the pull request, and the agent
reads the result with `gh`. If live plans are needed, add an opt-in variant with a read-only identity.

### GitHub access through an app

Developers sign in as themselves to a GitHub App with its device flow, added in
[digdir-agents#657](https://github.com/digdir/digdir-agents/pull/657):

```sh
agentctl github login dis-dev --app --client-id CLIENT_ID
```

- The agent reaches only what both the developer and the app can reach.
- Commits and pull requests carry the developer's name. GitHub does not let authors approve their own pull requests,
  so a teammate reviews them.
- The app can write contents and pull requests, and read Actions and checks. It cannot change workflow files, since a
  changed workflow can run with CI secrets. The agent gives the developer such changes as a patch.
- The agent opens draft pull requests. It never merges or pushes to `main`, and branch protection must enforce that.
- The token lasts 8 hours and is not refreshed yet
  ([digdir-agents#658](https://github.com/digdir/digdir-agents/issues/658)). When GitHub rejects it, the agent commits
  locally and asks the developer to sign in again.

### Repositories are cloned when needed

Nothing is cloned at boot, so each agent holds only what its task needs. The instructions list the public repositories
and what each is for. Developers can mount a checkout they already have with a personal variant.

A private repository with a complete map of the platform is planned. Using it is optional, for developers with access,
and the agent must work without it. Its name stays out of this public repository. The agent never copies its content
into public code, commits, issues or pull requests.

### Runtime

| Setting | Value |
| --- | --- |
| Size | 4 CPUs, 8 GiB memory, at most 60 GiB disk. Raise memory if kind tests run short |
| Network | Mediated, all hosts allowed except `metadata.google.internal` |
| Harnesses | Claude Code by default, Codex optional |
| Nested agents | `agentctl` is not in the image. The `nested` variants are there for the builder to try the image |

## Consequences

- The agent's results should match CI, at the cost of a slow first run in each service while its tools are built.
- Terraform errors that only a plan finds appear after the pull request is opened.
- UI changes come without screenshots, since there is no browser.
- With open network access, whatever the agent can read it could also send out. That includes the private map and any
  other private repository the developer and the app can both reach.
- The agent cannot change its own definition and try the result. That takes `agentctl update` on a developer's machine.

## Alternatives considered

- **An image per area** would be smaller, but there would be more to maintain, and work across areas would need several
  agents.
- **A shared bot user** would need its own access and upkeep, and would hide who started the work.
- **Cloning every repository at boot** would save a step but fill the agent with repositories most tasks don't need.
- **A network allowlist** would be tighter, but Go modules, Terraform providers, registries and Helm charts use many
  hosts, so it would break often.
- **k6, jsonnet, jsonnet-bundler and goreleaser** serve only a few CI jobs. The agent can install one when a task needs
  it.
- **yamllint and yamlfmt** would mostly report style the repositories don't enforce.

## Follow-up

- [ ] Install the GitHub App in both `dis-way` and `Altinn`. If one of them owns it, it must be public to be installed
      in the other. Give it the permissions above.
- [ ] Check that branch protection covers `main` in each repository.
- [ ] Move to the first agentctl release after `0.1.0-preview.15`, which will include the app sign-in. Until then,
      [build agentctl from source](../../README.md#run-the-agent).
- [ ] Create the private platform map and decide who has access.
- [ ] Try the kind tests, record the result here, and decide when the gate becomes hard.
