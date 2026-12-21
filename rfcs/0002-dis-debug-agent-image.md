- Feature Name: dis_debug_agent_image
- Title: The `dis-debug` agent and its image
- Start Date: 2026-12-18
- RFC PR: [dis-way/dis-dev-agents#3](https://github.com/dis-way/dis-dev-agents/pull/3)
- Github Issue: None.
- Product/Category: Developer tooling
- State: **REVIEW** (possible states are: **REVIEW**, **ACCEPTED** and **REJECTED**)

# Summary
[summary]: #summary

We add a second agent, `dis-debug`, for the team that operates DIS.
A developer uses it to examine problems in live environments.
The agent reads telemetry through the Model Context Protocol (MCP) server of Azure Managed Grafana (AMG).
The agent is read-only. It cannot change the environment, and it does not write to GitHub.
It gives a report of its findings to the developer. A person, or `dis-dev`, makes the fix.
This RFC specifies the image, the access of the agent, and the rules for the data that it reads.

# Motivation
[motivation]: #motivation

During an incident, developers spend most of the time on telemetry.
They go through many dashboards and queries, and they compare the results manually.
[RFC 0001](0001-dis-dev-agent-image.md) gave `dis-dev` no access to Azure or clusters, so it cannot help with this work.

We want an agent that can read live telemetry, but cannot change a running environment.

The expected outcome:

- A developer can ask the agent why a service fails or is slow in an environment.
- The agent queries metrics, logs and traces through Grafana, and compares them with the code.
- The agent gives a timeline, the evidence with links to Grafana, a probable cause and a proposed fix.
- The agent cannot change Azure resources, clusters, Grafana or GitHub.

# Guide-level explanation
[guide-level-explanation]: #guide-level-explanation

**Start the agent.** The developer gets a short-lived token for the DIS Grafana, and stores it on their machine, bound to the host of the Grafana endpoint. Then the developer starts their own variant, which Git ignores. See [Runtime](#runtime).

```sh
agentctl secret set dis-debug-grafana --hosts <grafana-endpoint-host>
agentctl claude login
agentctl github login dis-debug --app --client-id DIS_DEBUG_CLIENT_ID
agentctl apply -f agents/dis-debug/minimal/agent.mine.yaml --wait
```

**Examine a problem.** The developer writes: "Requests to the storage service in AT fail since 10:00. Find out why." The agent does these steps:

1. It reads the platform map in its instructions, and finds the dashboards and data sources for the service.
2. It queries metrics, logs and traces through the Grafana MCP server. It starts from the symptom.
3. It makes a hypothesis, and does more queries to confirm or reject it.
4. It clones the related repositories read-only, and finds the code or manifest that causes the problem.
5. It gives a report in the session.

The report contains:

- A timeline.
- The evidence, with the queries and links to Grafana panels.
- The probable cause, and how sure the agent is.
- A proposed fix.

**Make the fix.** The agent does not make the fix. The developer makes it, or gives the report to `dis-dev` as a task.

**When the token expires.** The Grafana token lasts a maximum of 8 hours. When Grafana rejects the token, the agent stops and asks the developer for a new one. The developer runs `agentctl secret set` again, and the running agent gets the new token at once.

# Reference-level explanation
[reference-level-explanation]: #reference-level-explanation

## A separate agent and a small image

- `dis-debug` is a separate agent definition in `agents/dis-debug/`. It is not a variant of `dis-dev`.
- The two agents have different tasks and different access, so their definitions must stay separate.
- The image uses the headless `ghcr.io/digdir/agentctl-base` image with a `minimal` stage only.
- CI publishes the image to `ghcr.io/dis-way/dis-dev-agents/dis-debug-minimal` for amd64 and arm64.
- The image has its own workflow, `.github/workflows/dis-debug-image.yml`. The GitHub App cannot change workflow files, so the agent gives this workflow to a developer as a patch.

## Tools

The base image already has git, gh, make, jq, Node.js and Python.

| Tool | Reason |
|---|---|
| yq | Reads the manifests in the GitOps repositories |

The image does not contain Go, Terraform, kind, Podman, `az`, `kubectl` or `kubelogin`.
The agent does not build or test code, and it does not get access to Azure or clusters.

## The Grafana MCP server

The agent uses the [MCP server that is part of Azure Managed Grafana](https://learn.microsoft.com/en-us/azure/managed-grafana/grafana-mcp-server).

- The server is at `https://<grafana-endpoint>/api/azure-mcp`. The harness connects to it as a remote MCP server over HTTP.
- Microsoft maintains the server, and the image does not contain it.
- Grafana is the only access of the agent to an environment. The agent queries Azure Monitor, Prometheus and Log Analytics through the Grafana data sources.
- DIS has one Grafana instance. It is connected to the Azure Monitor workspaces of all environments, including production, and its managed identity can read monitoring data in every subscription. There is no Grafana for one environment only.
- The service account of the agent may only query the data sources of the non-production environments: the AT environments and tt02. See [The first service account: non-production data only](#the-first-service-account-non-production-data-only).
- Some tools of the server possibly run as the managed identity of Grafana, and not with the permissions of the token. Then the data source permissions do not limit what these tools can read. The implementation must test this.
- Neither Claude Code nor Codex expands a variable in the URL of a server. A boot unit in the image writes the server into Claude Code's managed MCP configuration and into `/etc/codex/config.toml`, from `GRAFANA_URL`.
- The server also has tools that write: `amgmcp_dashboard_update` and `amgmcp_alert_update`. The Viewer role refuses them. The image also blocks them in both harnesses.

If the AMG server does not have the tools that we need, use [`mcp-grafana`](https://github.com/grafana/mcp-grafana) from Grafana Labs in the image.

## Grafana access

- The DIS Grafana gets a service account, `dis-debug-agent`, with the **Viewer** role.
- CI makes the service account, with the Terraform that defines the DIS Grafana. This is not `infrastructure/modules/grafana/` in `altinn-platform`: that module makes the Grafana instances of the service owners, and each of them would get the service account.
- CI also gives a group of trusted users permission to make tokens for this service account, and for no other. They do not need Grafana Admin, which only the CI identity has.
- A token must expire after a maximum of 8 hours. This is the same as the GitHub token in RFC 0001. Grafana sets its limit for tokens in days, so it cannot enforce this. A trusted user makes the token with a time to live of 8 hours or less.
- A Viewer cannot use Explore by default. The implementation must test that the MCP query tools work with the Viewer role.
- If they do not, we must agree on the smallest role that works. A role higher than Viewer needs a reason in the pull request that adds it.

## The first service account: non-production data only

The first version of the agent reads only the telemetry of the non-production environments: the AT environments and tt02.

- The `dis-debug-agent` service account may only query the data sources of these environments. CI sets these data source permissions, together with the service account.
- The token cannot query the data sources of production.
- tt02 has real external users. As far as the team knows, it does not have real personal data, but the agent follows the rules for personal data in tt02 as everywhere else. The organization-wide decision must cover tt02. This control is in Grafana, and not only in the instructions of the agent.
- The implementation must confirm that the DIS Grafana supports data source permissions for a service account, and that the MCP tools respect them. A tool that runs as the managed identity of Grafana can possibly read more. If so, the image blocks that tool, or we find another way to separate the data.
- Production gets its own decision and its own data source permissions, and it needs the privacy review.

## An organization-wide decision about agents that read logs

Logs and traces can contain personal data, and an agent sends what it reads to the model provider. The team cannot decide alone that agents can read logs.

- We need a decision for the whole organization about whether agents can read logs, and on which conditions.
- Until the organization decides, nobody runs the agent against Grafana. The definition, the image and the service account can be made before the decision.

## Credentials

The token stays on the host. It is never in the sandbox.

- The developer stores the token as an agentctl secret, `dis-debug-grafana`, bound to the host of the Grafana endpoint: `agentctl secret set dis-debug-grafana --hosts <grafana-endpoint-host>`.
- The agent's variant gives the secret to the agent as `GRAFANA_TOKEN`. The agent sees only an inert placeholder. The host replaces the placeholder with the token in requests to the hosts of the secret, and in no other requests.
- The harnesses send `Authorization: Bearer $GRAFANA_TOKEN` to the Grafana endpoint.
- A new token reaches a running agent when the developer stores it again. The agent does not restart.

The token can still reach Grafana's own HTTP API from the sandbox, for example with `curl`. The Viewer role is therefore the control that stops writes, not the MCP tools that the image blocks.

## Network

The network uses an allowlist. This is different from RFC 0001.
The agent reads telemetry, so we must limit where the agent can send data.
The rule for the list: a host is on it when a debug session needs it, and when nobody else can run a server on it that logs what it receives.
The manifest gives each host with a comment.

| Hosts | What the agent uses them for |
|---|---|
| The host of the DIS Grafana | Telemetry, through the MCP server |
| `github.com`, `*.github.com` and `*.githubusercontent.com` | `git` and `gh`: code, manifests, issues, pull requests and CI runs. The GitHub App only reads. See [GitHub access](#github-access) |
| The hosts of the model providers | The harnesses |
| `learn.microsoft.com`, `prometheus.io`, `grafana.com`, `kubernetes.io`, `*.sigs.k8s.io`, `fluxcd.io`, `opentelemetry.io`, `www.envoyproxy.io`, `gateway.envoyproxy.io`, `linkerd.io`, `kyverno.io`, `cert-manager.io`, `doc.traefik.io` and `docs.altinn.studio` | Reference docs for KQL, PromQL, Azure, and the components that DIS runs. A web search runs at the model provider, but the agent must reach a page to read it |
| `*.github.io`, `charts.jetstack.io`, `helm.linkerd.io` and `valkey.io` | The Helm charts that the `HelmRepository` sources in `gitops-manifests` pin, at the version that runs |
| `ghcr.io`, `mcr.microsoft.com`, `*.data.mcr.microsoft.com`, `registry-1.docker.io`, `auth.docker.io`, `production.cloudfront.docker.com`, `hub.docker.com`, `quay.io` and `*.quay.io` | The digest and labels of the image that a manifest pins, with anonymous pulls |
| `azure.status.microsoft` and `www.githubstatus.com` | Outages at Azure or GitHub |

Hosts that are left out:

- `altinncr.azurecr.io`: it needs an Entra token, and the agent has no Entra access.
- `registry.k8s.io`: it redirects to Google Cloud and Amazon S3 storage, where anyone can host content.
- `proxy.golang.org`, `sum.golang.org` and `pkg.go.dev`: a request for a module on any domain makes the proxy fetch from that domain, so the agent could send data to any host through them. The image has no Go.
- `*.grafana.azure.com`, `*.azurewebsites.net`, `*.azurecontainerapps.io` and other wildcards where anyone can run a server.
- Package registries, such as npm and PyPI: the agent does not install tools during a session.
- The public endpoints of the environments: Grafana is the only access of the agent to an environment.

This repository is public, so the manifest cannot name the Grafana endpoint, and it does not allow Grafana. The developer's variant gives the list again with the Grafana host, because a variant replaces a list of hosts. The agent can therefore not send data to another Azure Managed Grafana instance.

`metadata.google.internal` stays denied.

## GitHub access

- The agent uses the GitHub App device flow, as `dis-debug`.
- The agent only reads. It clones repositories and reads issues, pull requests and CI runs.
- The agent must not push, open issues or pull requests, or write comments.
- agentctl cannot limit what a GitHub token can do. `github.com` is on the allowlist, so a token that can write could send telemetry to a public repository.
- `dis-debug` therefore has its own GitHub App, with only read access: Contents, Issues, Pull requests and Actions. A developer must not sign in with the App of `dis-dev`, which can push.

## Data in the telemetry

Logs and traces can contain personal data, such as national identity numbers and names.
The agent sends what it reads to the model provider.

- The organization must decide that agents can read logs before the agent is used. See [An organization-wide decision about agents that read logs](#an-organization-wide-decision-about-agents-that-read-logs).
- The first version reads only the AT environments and tt02. The data source permissions of the service account enforce this. See [The first service account: non-production data only](#the-first-service-account-non-production-data-only).
- A privacy review, or a data protection impact assessment (DPIA), must approve the agent before it is used for production. Until then, the agent does not query production, and it does not use tools that read all subscriptions.
- The agent must not copy log lines or attributes with personal data into its output. It writes a summary, and gives the query and a link to Grafana. A person can open the link with their own access.
- The agent must not store telemetry in files outside the session.

## Instructions and skills

| File | Content |
|---|---|
| `instructions.md` | The rules in this RFC, and a platform map |
| `skills/investigate/SKILL.md` | A loop to examine a problem: symptom, hypothesis, query, evidence. It includes the PromQL and KQL patterns that the team uses |

The platform map gives:

- The environments, and how to find the data of each environment in the DIS Grafana: the workspaces, data sources, subscriptions and clusters.
- The most important data sources.
- Where to find the dashboards and service level objectives (SLOs) of each service.

The platform map must not include the name of a private repository, because this repository is public.
The implementation pull request contains the text of the instructions and the skill.

## Runtime

| Setting | Value |
|---|---|
| Size | 2 CPUs, 4 GiB memory and a maximum of 20 GiB disk |
| Network | Mediated, with an allowlist. See [Network](#network) |
| Harnesses | Claude Code by default. Codex is optional |
| Variants | The Grafana endpoint must not be in this public repository. Each developer keeps a variant, `agent.mine.yaml`, on their machine, and Git ignores it. It sets `GRAFANA_URL` and gives the allowlist with the Grafana host. The README shows how to write it |
| Nested agents | The image does not have `agentctl`. The builder uses `nested` variants to try the image |

## Implementation

1. ~~Find out if agentctl can add a header for a host other than GitHub, and if it can give a read-only GitHub token.~~ It can keep a token on the host for any host. It cannot give a read-only GitHub token.
2. Get the organization-wide decision about agents that read logs.
3. In the Terraform that defines the DIS Grafana, let CI make the `dis-debug-agent` service account with the Viewer role, give it permission to query only the data sources of the AT environments and tt02, and give a group of trusted users permission to make tokens for it.
4. Test the MCP query tools against the DIS Grafana with a token of the service account. Confirm that the tools cannot read the data sources of production, and find out which tools run as the managed identity of Grafana. Record the result in this RFC.
5. Write the platform map and the `investigate` skill.
6. Add the agent definition, the variants and the brief in the [README](../README.md).
7. Give the image workflow to a developer as a patch.
8. Do the privacy review before the agent is used for production.

# Drawbacks
[drawbacks]: #drawbacks

- All requests come from one service account, so the Grafana audit log does not show which developer started the work.
- A developer must make a new token for each session, and again after 8 hours.
- Telemetry goes to the model provider. A summary can still contain personal data that the agent did not find.
- The first version reads only the AT environments and tt02. It cannot help with incidents in production, which are the most important incidents.
- If some MCP tools run as the managed identity of Grafana, the data source permissions do not limit them, and the image must block them.
- The agent cannot be used before the organization decides that agents can read logs.
- With the allowlist, the agent cannot install a tool from the internet during a session.
- The team must maintain one more image and its workflow.

# Rationale and alternatives
[rationale-and-alternatives]: #rationale-and-alternatives

Grafana already has the telemetry of all environments, with access control and an audit log.
One read-only identity in Grafana gives the agent the data that it needs, with a small risk.
If we do not do this, developers continue to collect and compare telemetry manually during incidents.

| Alternative | Why we did not select it |
|---|---|
| A variant of `dis-dev` | `dis-dev` can push, and it has open network access. A debug agent must have less access, so it needs its own definition |
| Direct access to clusters or Azure with `kubectl` or `az` | It needs more identities and more permissions, and it is easy to make a change by mistake |
| `mcp-grafana` from Grafana Labs | It adds a server to the image that we must maintain. We keep it as the fallback |
| The Entra identity of the developer | The audit log shows the person. But the sandbox has no browser, and agentctl cannot mediate Entra tokens yet |
| A service principal or a managed identity | It gives a long-lived identity to the agent, and it gives no advantage over a service account token |
| Start the agent from an alert | It needs more decisions about trust and cost. We start with interactive use |
| Production in the first version | It needs the privacy review first |

# Prior art
[prior-art]: #prior-art

- [RFC 0001](0001-dis-dev-agent-image.md) specifies `dis-dev`. This RFC uses the same structure, base image, harnesses and GitHub App login.
- RFC 0001 gives a read-only Azure identity as a future possibility. This RFC uses Grafana instead.
- [RFC 0022 in altinn-platform](https://github.com/Altinn/altinn-platform/blob/main/rfcs/0022-self-service-slo.md) specifies that alerts are Grafana alert rules on the Azure Monitor workspace. The agent reads the same data.
- Microsoft documents the [AMG MCP server](https://learn.microsoft.com/en-us/azure/managed-grafana/grafana-mcp-server) and its [authentication](https://learn.microsoft.com/en-us/azure/managed-grafana/how-to-authenticate-data-plane-api).

# Unresolved questions
[unresolved-questions]: #unresolved-questions

To resolve before we accept this RFC:

- Does the organization allow agents to read logs, and on which conditions?
- ~~Can agentctl add the Grafana token on the host, so that the token is not in the sandbox?~~ Yes. A secret that agentctl stores is replaced on the host. See [Credentials](#credentials).
- ~~Does the team accept the token file in the sandbox as a temporary solution?~~ Not needed.

To resolve during the implementation:

- Do the MCP query tools work with the Viewer role?
- Which MCP tools run as the managed identity of Grafana, and what can they read?
- Does the DIS Grafana support data source permissions for a service account, and do the MCP tools respect them?
- ~~Can agentctl give a read-only GitHub token?~~ No. The GitHub account in a manifest has no permissions to set. The instructions are the control, together with what the GitHub App may do.
- ~~Which hosts does the agent need in the allowlist?~~ See [Network](#network). The list is a first guess at what a debug session needs: change it when sessions show that a host is missing or not used.
- Does tt02 have real personal data in its telemetry?
- ~~Who makes the Grafana tokens, and how?~~ CI makes the service account and gives a group of trusted users permission to make tokens for it. Which group?

To resolve before production:

- Does the privacy review approve the agent for production telemetry?
- Which data source permissions does the service account get for production?

# Future possibilities
[future-possibilities]: #future-possibilities

- When agentctl can mediate Entra tokens, use the identity of the developer. Then the Grafana audit log shows the person.
- Start the agent from an alert, and post the first report to the on-call developer.
- Let the agent open a GitHub issue with its report, after a person reviews it and removes telemetry.
- Give the report to `dis-dev` automatically as a task.
