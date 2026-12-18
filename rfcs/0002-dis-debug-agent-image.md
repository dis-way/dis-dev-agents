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

**Start the agent.** The developer gets a short-lived Grafana token for the environment, and stores it on their machine, bound to the host of that environment's Grafana endpoint. Then the developer starts their own variant for that environment, which Git ignores. See [Runtime](#runtime).

```sh
agentctl secret set dis-debug-grafana-at --hosts <at-endpoint-host>
agentctl claude login
agentctl github login dis-debug --app --client-id CLIENT_ID
agentctl apply -f agents/dis-debug/minimal/agent.at.yaml --wait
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
- Each variant contains the Grafana endpoint of one environment. One session can only query that environment.
- Neither Claude Code nor Codex expands a variable in the URL of a server. A boot unit in the image writes the server into Claude Code's managed MCP configuration and into `/etc/codex/config.toml`, from `GRAFANA_URL`.
- The server also has tools that write: `amgmcp_dashboard_update` and `amgmcp_alert_update`. The Viewer role refuses them. The image also blocks them in both harnesses.

If the AMG server does not have the tools that we need, use [`mcp-grafana`](https://github.com/grafana/mcp-grafana) from Grafana Labs in the image.

## Grafana access

- Each Grafana instance gets a service account, `dis-debug-agent`, with the **Viewer** role.
- Terraform manages the service accounts, together with `infrastructure/modules/grafana/` in `altinn-platform`.
- A developer makes a token for each session. The token must expire after a maximum of 8 hours. This is the same as the GitHub token in RFC 0001.
- A Viewer cannot use Explore by default. The implementation must test that the MCP query tools work with the Viewer role.
- If they do not, we must agree on the smallest role that works. A role higher than Viewer needs a reason in the pull request that adds it.

## Credentials

The token stays on the host. It is never in the sandbox.

- The developer stores the token as an agentctl secret, `dis-debug-grafana-<env>`, bound to the host of the environment's Grafana endpoint: `agentctl secret set dis-debug-grafana-at --hosts <at-endpoint-host>`.
- The agent's variant gives the secret to the agent as `GRAFANA_TOKEN`. The agent sees only an inert placeholder. The host replaces the placeholder with the token in requests to the hosts of the secret, and in no other requests.
- The harnesses send `Authorization: Bearer $GRAFANA_TOKEN` to the Grafana endpoint.
- A new token reaches a running agent when the developer stores it again. The agent does not restart.

The token can still reach Grafana's own HTTP API from the sandbox, for example with `curl`. The Viewer role is therefore the control that stops writes, not the MCP tools that the image blocks.

## Network

The network uses an allowlist. This is different from RFC 0001.
The agent reads telemetry, so we must limit where the agent can send data.
The image needs only a small number of hosts:

- Azure Managed Grafana, `*.grafana.azure.com`
- `github.com`, `*.github.com` and `*.githubusercontent.com`, which `git` and `gh` use
- The hosts that the harnesses need to reach the model providers

This repository is public, so the manifest cannot name our Grafana endpoints, and it allows every `*.grafana.azure.com` host. The token goes only to the host that it is stored for. A developer can allow only their own endpoint in their variant.

`metadata.google.internal` stays denied.

## GitHub access

- The agent uses the same GitHub App device flow as `dis-dev`.
- The agent only reads. It clones repositories and reads issues, pull requests and CI runs.
- The agent must not push, open issues or pull requests, or write comments.
- If agentctl can give the agent a token with read-only permissions, use it. Then the instructions are not the only control.

## Data in the telemetry

Logs and traces can contain personal data, such as national identity numbers and names.
The agent sends what it reads to the model provider.

- The first version supports only the dev, AT and TT environments.
- A privacy review, or a data protection impact assessment (DPIA), must approve the agent before it can read production telemetry. When the review approves it, we add a variant for production.
- The agent must not copy log lines or attributes with personal data into its output. It writes a summary, and gives the query and a link to Grafana. A person can open the link with their own access.
- The agent must not store telemetry in files outside the session.

## Instructions and skills

| File | Content |
|---|---|
| `instructions.md` | The rules in this RFC, and a platform map |
| `skills/investigate/SKILL.md` | A loop to examine a problem: symptom, hypothesis, query, evidence. It includes the PromQL and KQL patterns that the team uses |

The platform map gives:

- The environments, and the Grafana instance of each environment.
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
| Variants | One for each environment, such as `agent.at.yaml`. Each one contains the Grafana endpoint of its environment and the name of its token. The endpoints must not be in this public repository, so each developer keeps these variants on their machine, and Git ignores them. The README shows how to write one |
| Nested agents | The image does not have `agentctl`. The builder uses `nested` variants to try the image |

## Implementation

1. ~~Find out if agentctl can add a header for a host other than GitHub, and if it can give a read-only GitHub token.~~ It can keep a token on the host for any host. It cannot give a read-only GitHub token.
2. Add the `dis-debug-agent` service accounts with the Viewer role to the Grafana module in Terraform.
3. Test the MCP query tools against one Grafana instance with a Viewer token. Record the result in this RFC.
4. Write the platform map and the `investigate` skill.
5. Add the agent definition, the variants and the brief in the [README](../README.md).
6. Give the image workflow to a developer as a patch.
7. Do the privacy review before we add a variant for production.

# Drawbacks
[drawbacks]: #drawbacks

- All requests come from one service account, so the Grafana audit log does not show which developer started the work.
- A developer must make a new token for each session, and again after 8 hours.
- Telemetry goes to the model provider. A summary can still contain personal data that the agent did not find.
- The first version cannot help with incidents in production. These are the most important incidents.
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

- ~~Can agentctl add the Grafana token on the host, so that the token is not in the sandbox?~~ Yes. A secret that agentctl stores is replaced on the host. See [Credentials](#credentials).
- ~~Does the team accept the token file in the sandbox as a temporary solution?~~ Not needed.

To resolve during the implementation:

- Do the MCP query tools work with the Viewer role?
- ~~Can agentctl give a read-only GitHub token?~~ No. The GitHub account in a manifest has no permissions to set. The instructions are the control, together with what the GitHub App may do.
- Which hosts does the harness need in the allowlist? The manifest lists them. See [Network](#network).
- Who makes the Grafana tokens, and how?

To resolve before production:

- Does the privacy review approve the agent for production telemetry?

# Future possibilities
[future-possibilities]: #future-possibilities

- When agentctl can mediate Entra tokens, use the identity of the developer. Then the Grafana audit log shows the person.
- Start the agent from an alert, and post the first report to the on-call developer.
- Let the agent open a GitHub issue with its report, after a person reviews it and removes telemetry.
- Give the report to `dis-dev` automatically as a task.
