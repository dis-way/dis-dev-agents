- Feature Name: dis_dev_agent_image
- Title: The `dis-dev` agent and its development image
- Start Date: 2026-12-16
- RFC PR: [dis-way/dis-dev-agents#1](https://github.com/dis-way/dis-dev-agents/pull/1)
- Github Issue: None.
- Product/Category: Developer tooling
- State: **ACCEPTED** (possible states are: **REVIEW**, **ACCEPTED** and **REJECTED**)

# Summary
[summary]: #summary

We add one developer agent, `dis-dev`, for the team that develops DIS.
The agent runs with [agentctl](https://github.com/digdir/digdir-agents/tree/main/agentctl).
Its image contains the tools to build, test and check changes in the DIS repositories.
The agent opens draft pull requests as the developer. It has no access to Azure or to clusters.
This RFC specifies the content of the image and the permissions of the agent.

# Motivation
[motivation]: #motivation

The DIS team works in the [dis-way](https://github.com/dis-way) organization and in [Altinn/altinn-platform](https://github.com/Altinn/altinn-platform).
One task often changes Go operators, Terraform modules, GitOps manifests and the console user interface (UI).
We want an agent that can do this work and run the same checks as continuous integration (CI).

The expected outcome:

- A developer can give the agent a task that spans more than one DIS repository.
- The agent runs the checks of the component before it pushes, so its results match CI.
- A teammate reviews each change before the merge.
- The agent cannot change Azure resources or clusters.

# Guide-level explanation
[guide-level-explanation]: #guide-level-explanation

The [README](../README.md) contains the short brief that `agentctl new` uses to build the agent.

**Start the agent.** The developer signs in to GitHub as themselves and starts the agent:

```sh
agentctl claude login
agentctl github login dis-dev --app --client-id CLIENT_ID
agentctl apply -f agents/dis-dev/minimal/agent.yaml --wait
```

**Change an operator.** The developer asks for a change in `services/dis-pgsql-operator`. The agent does these steps:

1. It clones `altinn-platform` and reads the `AGENTS.md` file.
2. It makes the change and runs `make run-checks-ci`.
3. It runs govulncheck on the Go module, and tries the kind tests.
4. It opens a draft pull request. The description says what ran, what did not run, and why.

A teammate reviews the pull request. The agent does not merge it.

**Change a Terraform module.** The agent runs `terraform fmt` and `terraform validate`, and updates the terraform-docs output.
It cannot make a plan against real state. CI makes the plan on the pull request, and the agent reads the result with `gh`.

**Change a workflow file.** The agent cannot push this change. It gives the change to the developer as a patch.

**When the login expires.** The GitHub token lasts 8 hours. When GitHub rejects the token, the agent commits locally and asks the developer to sign in again.

**Use an existing checkout.** The agent clones nothing when it starts. A developer can mount a local checkout with a [personal variant](../README.md#use-a-checkout-you-already-have).

# Reference-level explanation
[reference-level-explanation]: #reference-level-explanation

We selected the tools from the Makefiles, `go.mod` files and CI workflows of the public repositories on 2026-12-16:

- `altinn-platform` has 14 Go modules, which include 8 kubebuilder operators, and a TypeScript UI. Most of its Makefiles use Podman by default.
- `gitops-manifests` has approximately 570 YAML files. Its pull request check builds them with kustomize and compares the output with dyff.
- `terraform-azurerm-dis-modules` checks `terraform fmt`, `terraform validate` and that the terraform-docs output is current.

## One agent and one headless image

- `dis-dev` covers Go operators, Terraform, GitOps manifests and the console UI.
- The definition is in `agents/dis-dev/` in this repository, with a `minimal` stage only.
- The image uses the headless `ghcr.io/digdir/agentctl-base` image and its `containers` feature.
- CI publishes the image to the GitHub Container Registry (GHCR) for amd64 and arm64.

## Tools

The base image already has git, gh, make, jq, shellcheck, Node.js and Python.

| Tool | Reason |
|---|---|
| Go | Builds and tests the operators and services |
| kubebuilder | Scaffolded the operators |
| Podman | Base image feature. Builds images and runs the kind nodes |
| kind, kubectl | The Makefiles expect that both are installed |
| kustomize | Builds manifests outside the operators |
| dyff | The comparison in the `gitops-manifests` check |
| Terraform | Formats and validates the modules |
| terraform-docs | CI fails when the README of a module is out of date |
| Bun | All checks in `dis-console-ui` |
| Trivy | Scans images before a push |
| govulncheck | Checks Go vulnerabilities before a push |
| actionlint, tflint, kubeconform | Advisory checks of workflows, Terraform and manifests. They are new to these repositories |

Versions change frequently, so this RFC does not give them. The [README](../README.md#brief-for-agentctl-new) gives the versions.

- Use the latest stable release of Go. Go builds modules that require an older version, and the service images use a recent version.
- Each tool that the image installs must have a pinned version and a verified checksum. Renovate updates the versions.

## Tools that each repository pins

The Makefile of each service installs its own pinned version of these tools into `bin/`:

- `golangci-lint`, which some services build with plugins
- `controller-gen`
- `setup-envtest`
- `kustomize` for the operators

The version in the repository has priority. The image only fills the Go caches for these tools, outside `/home/agent`.

## Checks before pushing

These checks are instructions to the agent. They are not Git hooks.

| Check | When | Result |
|---|---|---|
| CI checks of the component | Always, and first | The agent reports what ran |
| Trivy | The change touches a Dockerfile or the dependencies of an image | The agent fixes what its change introduced before it pushes |
| govulncheck | On each Go module that the agent changes | The agent fixes what its change introduced and reports the rest |
| actionlint, tflint, kubeconform | The change touches files that they check | Advisory. The agent reports only findings on lines that it changed |

- Trivy uses the settings from CI: `CRITICAL` and `HIGH`, only fixable findings, operating system and library packages, and the `.trivyignore` file of the service.
- The agent must ask before it adds an entry to `.trivyignore`.
- The agent must not reformat code that is not related to the change.

## kind tests

The kind tests are a soft gate.
The image build process includes a test of `make test-e2e-kind-ci` in `services/dis-pgsql-operator`, in an agent sandbox.
We record the result, but a failure does not block the image.
The agentctl changelog shows that kind ran in a sandbox. We have not tried our own tests there.

- Add missing kernel options in [libkrunfw](https://github.com/digdir/libkrunfw).
- Make this a hard gate when the tests pass reliably.

## No access to Azure or clusters

The image does not have `az` or `kubelogin`, and the agent gets no Azure credentials.
The agent can run `terraform init -backend=false`, `terraform fmt` and `terraform validate`.

## GitHub access

Developers sign in to a GitHub App with its device flow, which [digdir-agents#657](https://github.com/digdir/digdir-agents/pull/657) added.

- The agent can reach only what both the developer and the app can reach.
- Commits and pull requests have the name of the developer. GitHub does not let authors approve their own pull requests, so a teammate must review them.
- The app can write contents and pull requests, and can read Actions and checks.
- The app cannot change workflow files, because a changed workflow can run with CI secrets.
- In some repositories, CI runs code from a pull request with secrets, also for a draft. Do not install the app on these repositories.
- The agent must not create or push tags, because a tag can start a release workflow.
- Some repositories require signed commits on `main`. agentctl cannot sign commits yet. This support is in progress.
- The agent opens draft pull requests. It must not merge or push to `main`. Branch protection must enforce this rule.
- agentctl does not refresh the token yet. See [digdir-agents#658](https://github.com/digdir/digdir-agents/issues/658).

## Repositories

The agent clones a repository only when the task needs it. The instructions list the public repositories and the purpose of each.

We plan a private repository with a complete map of the platform:

- The map is optional, for developers who have access. The agent must work without it.
- Do not write the name of the private repository in this public repository.
- The agent must not copy content from it into public code, commits, issues or pull requests.

## Runtime

| Setting | Value |
|---|---|
| Size | 4 CPUs, 8 GiB memory and a maximum of 60 GiB disk. Increase the memory if the kind tests need more |
| Network | Mediated. All hosts are allowed except `metadata.google.internal` |
| Harnesses | Claude Code by default. Codex is optional |
| Nested agents | The image does not have `agentctl`. The builder uses the `nested` variants to try the image |

## Implementation

1. Install the GitHub App in both `dis-way` and `Altinn`, with the permissions above. If one of them owns the app, the app must be public. Install it only on repositories where CI does not give secrets to code from a pull request.
2. Make sure that branch protection covers `main` in each repository.
3. Build the agent from the [README](../README.md#brief-for-agentctl-new).
4. Try the kind tests and record the result in this RFC.
5. When agentctl can sign commits, test it with one pull request to a repository that requires signed commits.
6. Use the first agentctl release after `0.1.0-preview.15`, which will include the app login. Until then, [build agentctl from source](../README.md#run-the-agent).
7. Create the private platform map and decide who has access.

# Drawbacks
[drawbacks]: #drawbacks

- The network is open, so the agent can send out all data that it can read. This includes the private map and other private repositories that the developer and the app can reach.
- The agent cannot push to a repository that does not have the app. It gives the change to the developer as a patch.
- The app can write contents, so the agent can push tags. A tag starts a release workflow in `altinn-platform` without review. Tag protection is not possible, because release-please creates the tags. Only the instructions of the agent prevent this.
- The first run in each service is slow, because the Makefile builds its tools.
- Some Terraform errors appear only in a plan. The agent finds them after it opens the pull request.
- UI changes have no screenshots, because the image has no browser.
- The agent cannot change its own definition and try the result. A developer must run `agentctl update` on their machine.
- The team must maintain one large image.

# Rationale and alternatives
[rationale-and-alternatives]: #rationale-and-alternatives

One image matches how the team works, because one task often spans several areas.
If we do not do this, each developer must set up and maintain their own agent environment.

| Alternative | Why we did not select it |
|---|---|
| One image for each area | Each image is smaller, but there is more to maintain. Work across areas needs several agents |
| A shared bot user | It needs its own access and maintenance, and it hides who started the work |
| Clone all repositories at start | It saves a step, but most tasks do not need most repositories |
| A network allowlist | It is more secure. But Go modules, Terraform providers, registries and Helm charts use many hosts, so it breaks often |
| Include k6, jsonnet, jsonnet-bundler and goreleaser | Only a few CI jobs use them. The agent can install one when a task needs it |
| Include yamllint and yamlfmt | They mostly report style rules that the repositories do not enforce |

# Prior art
[prior-art]: #prior-art

- agentctl supplies the base image, the sandbox and the GitHub App login. This RFC adds only the DIS tools and rules.
- The agentctl changelog shows that kind ran in a sandbox.

We did not examine agent images from other projects.

# Unresolved questions
[unresolved-questions]: #unresolved-questions

To resolve before we accept this RFC:

- Does the team accept the risk of open network access?
- Which organization owns the GitHub App?

To resolve during the implementation:

- Do the kind tests pass in the sandbox, and is 8 GiB of memory sufficient?
- When do the kind tests become a hard gate?
- How does the agent sign commits, before the agentctl support is ready?
- Who gets access to the private platform map?

# Future possibilities
[future-possibilities]: #future-possibilities

- If the team needs live Terraform plans, add an opt-in variant with a read-only Azure identity.
