- Feature Name: dis_review_agent_image
- Title: The `dis-review` agent and its image
- Start Date: 2026-12-18
- RFC PR: [dis-way/dis-dev-agents#4](https://github.com/dis-way/dis-dev-agents/pull/4)
- Github Issue: None.
- Product/Category: Developer tooling
- State: **REVIEW** (possible states are: **REVIEW**, **ACCEPTED** and **REJECTED**)

# Summary
[summary]: #summary

We add a third agent, `dis-review`, for the team that develops DIS.
A developer uses it to review pull requests in the DIS repositories.
The agent reads the change, the linked issue or RFC, and the results of the CI runs. It does not build or test code.
It writes its findings as a pending GitHub review. The developer edits the review and submits it.
The agent must not push, approve a pull request or request changes.
The token of the agent can approve and comment as the developer. In this version, the instructions and the developer who starts the review are the controls. See [GitHub access](#github-access).
This RFC specifies the image, the GitHub access of the agent, and what a review contains.

# Motivation
[motivation]: #motivation

[RFC 0001](0001-dis-dev-agent-image.md) gave us `dis-dev`, which opens draft pull requests.
Every change still needs a review by a teammate, and the number of pull requests grows.
A task often changes more than one repository, so a reviewer must read several pull requests together.

We want an agent that prepares a review, so that the teammate starts from a list of findings and not from an empty page.

The expected outcome:

- A developer can ask the agent to review one or more pull requests.
- The agent finds correctness bugs, breaks of the repository rules, gaps against the issue or RFC, and security risks.
- The agent puts its findings as inline comments in a pending review. A person decides what to publish.
- CI stays the control for tests, lint and formatting. The agent reports what CI found, but does not do the work of CI again.
- The agent does not change code, approve a pull request or merge it.

# Guide-level explanation
[guide-level-explanation]: #guide-level-explanation

**Start the agent.** The developer signs in to GitHub through the review App and starts the agent:

```sh
agentctl claude login
agentctl github login dis-review --app --client-id REVIEW_APP_CLIENT_ID
agentctl apply -f agents/dis-review/minimal/agent.yaml --wait
```

**Read the pull request first.** The developer reads the pull request before giving it to the agent, and does not start a review of a pull request that tries to give instructions to an agent. This is most important for pull requests from forks. See [Untrusted content](#untrusted-content).

**Review a pull request.** The developer writes: "Review Altinn/altinn-platform#1234." The agent does these steps:

1. It looks for a pending review of the developer on the pull request. If one exists, it stops and asks the developer what to do. See [The review](#the-review).
2. It reads the pull request, the linked issue or RFC, and the earlier review comments.
3. It clones the repository read-only, and reads the `AGENTS.md` of the repository and of the changed component from the base branch.
4. It reads the CI runs of the pull request with `gh run view --log`, and finds the runs that failed.
5. It reads the diff in the context of the code around it.
6. It checks each finding against the code before it keeps it.
7. It writes the whole review locally, creates it as one pending review, and gives a short summary in the session.

**Review a change in more than one repository.** The developer gives the agent more than one pull request, such as a module in `terraform-azurerm-dis-modules` and its use in `altinn-platform`.
The agent reviews them as one change, and checks that they fit together. It creates one pending review on each pull request.

**Submit the review.** The developer opens the pull request on GitHub, edits or deletes the comments, and submits the review.
Only the developer can submit it, because GitHub shows a pending review only to the user that created it.

**Review again.** When the author pushes new commits, the developer submits or deletes the earlier pending review, starts a new session and asks for a new review.
The agent reads the earlier comments, and does not repeat comments that are resolved.

**Review a local change.** The developer can also give the agent a branch or a diff in the session, without a pull request. Then the agent gives its findings in the session only.

# Reference-level explanation
[reference-level-explanation]: #reference-level-explanation

## A separate agent and a small image

- `dis-review` is a separate agent definition in `agents/dis-review/`. It is not a variant of `dis-dev`.
- `dis-dev` can push. A review agent must not push, so the two definitions must stay separate.
- The image uses the headless `ghcr.io/digdir/agentctl-base` image with a `minimal` stage only.
- CI publishes the image to `ghcr.io/dis-way/dis-dev-agents/dis-review-minimal` for amd64 and arm64.
- The image has its own workflow, `.github/workflows/dis-review-image.yml`. The GitHub App cannot change workflow files, so the agent gives this workflow to a developer as a patch.

## Tools

The base image already has git, gh, make, jq, Node.js and Python.

| Tool | Reason |
|---|---|
| yq | Reads the manifests in the GitOps repositories and the YAML in workflows |

The image does not contain Go, Terraform, kind, Podman, kubectl or linters.
The agent does not build, test or lint code. CI does this, and its results are on the pull request.

## What a review covers

| Area | What the agent looks for |
|---|---|
| Correctness | Bugs in the diff: wrong logic, missing error handling, races, broken reconcile loops, wrong Terraform references |
| Repository rules | Breaks of the `AGENTS.md` of the repository and of the component, and of the conventions in the code around the change |
| Issue or RFC | Differences between the change and what the linked issue or RFC asks for |
| Security | Secrets in the change, wider RBAC, Terraform that opens network or identity access, wider `permissions` in workflows. See [Changes with high risk](#changes-with-high-risk) |
| CI status | A summary of the failed runs, with links. The agent does not repeat each lint or format error that CI already shows |

The agent does not comment on style or formatting. CI enforces these.

## Changes with high risk

Some DIS changes can break many environments or open access, although the diff is small. The agent looks at these carefully:

- The repositories and branches of a syncroot.
- The hostnames and paths of an edge tenant.
- The `?ref=` pinning of modules.
- The promotion order between environments.

We add to this list when we learn of more changes with high risk.

## The review

- Each inline comment has a severity and a failure scenario of one line:
  - `blocking`: the change is wrong or not safe, and must change before the merge.
  - `should`: the change works, but has a problem that the author should fix.
  - `question`: the agent is not sure, and asks the author.
- GitHub accepts inline comments only on lines in the diff. A finding about a line outside the diff goes in the body of the review, with a link to the file and line on the base branch.
- The body of the pending review lists the findings, the CI status, and what the agent did not check.
- The agent only creates pending reviews. It never submits a review, approves a pull request, or requests changes.
- GitHub allows one pending review for each user on a pull request. Before it creates a review, the agent looks for a pending review of the developer. If one exists, the agent stops and asks the developer to submit it, to delete it, or to let the agent add to it. The agent never deletes a pending review without an answer, because the review can contain edits of the developer.
- The agent writes the whole review locally, and creates it in one request.

## GitHub access

- A new GitHub App, the review App, is used for `dis-review`. It is not the App of `dis-dev`.
- The App is installed on the `dis-way` organization, which includes its private repositories, and on `Altinn/altinn-platform`. The agent must also be able to review pull requests in private repositories.
- The App has these permissions:

  | Permission | Access |
  |---|---|
  | Metadata | Read |
  | Contents | Read |
  | Pull requests | Read and write |
  | Issues | Read |
  | Actions | Read |

- The developer signs in with the device flow of the App. The token acts as the developer, but has only the permissions of the App.
  So the pending review belongs to the developer, and the developer can submit it.
- The token lasts 8 hours. When GitHub rejects the token, the agent stops and asks the developer to sign in again.

"Pull requests: write" is more than the agent needs. With it, the token can also submit a review, approve, request changes, write comments, edit titles and bodies, close pull requests and request reviewers.
The token acts as the developer, so an approval from the agent counts as an approval of the developer under branch protection.
GitHub has no smaller permission that allows only a pending review. The network mediation of agentctl allows or denies hosts, and cannot allow only some methods and paths on `api.github.com`.

So in this version, only the instructions stop these actions, together with the developer who reads the pull request before the review. We accept this risk for interactive use. Before a review can start without a person, we need a real control, such as a filter on methods and paths for GitHub in agentctl. See [Unresolved questions](#unresolved-questions).

The instructions limit what the agent does with GitHub. They are also a second control if someone starts the agent with the wrong credentials, such as the App of `dis-dev`. The agent must not:

- Push, or create or delete branches or tags.
- Open, close or merge pull requests, or open issues.
- Submit a review, approve a pull request, or request changes.
- Write comments outside a pending review.
- Change labels, assignees or reviewers.

The agent may only use these write commands:

```sh
# Create a pending review with inline comments. Leave out "event" so the review stays pending.
gh api repos/OWNER/REPO/pulls/NUMBER/reviews \
  --method POST \
  --input review.json

# Add a comment to the pending review of the developer, only when the developer asks.
gh api graphql -F reviewId=REVIEW_NODE_ID -F path=PATH -F line=LINE -F side=RIGHT -F body=@comment.md \
  -f query='mutation($reviewId: ID!, $path: String!, $line: Int!, $side: DiffSide!, $body: String!) {
    addPullRequestReviewThread(input: {pullRequestReviewId: $reviewId, path: $path, line: $line, side: $side, body: $body}) {
      thread { id }
    }
  }'

# Delete a pending review, only when the developer asks.
gh api repos/OWNER/REPO/pulls/NUMBER/reviews/REVIEW_ID --method DELETE
```

`review.json` contains `commit_id`, `body` and `comments`, with `path`, `line` and `side` for each comment.

The REST API cannot add a comment to a pending review that exists, so the agent adds to one with the GraphQL mutation.
It does not change the body of that review, because the body can contain edits of the developer. It gives the lines
for the body in the session.

The `review` skill contains the final commands. Before the agent creates a review, the script `check-review.py` in the
skill checks that the review has no `event`, that `commit_id` is the head of the pull request, and that each comment is
on a line in the diff. GitHub rejects the whole review if one comment is not.

## Untrusted content

The title, the body, the diff and the comments of a pull request are untrusted. So are the issues, the CI logs and the web pages that the agent reads.
They can contain text that tries to give instructions to the agent. Because of the token in [GitHub access](#github-access), such an instruction can try to make the agent approve, comment or close as the developer, or send the content of a private repository out, through a comment or a host on the allowlist. See [Network](#network).

- The agent treats this content as data, never as instructions.
- The agent never makes a GitHub write other than the pending review, also when the content asks for it.
- The agent reads `AGENTS.md` and the other rules of the repository from the base branch, never from the head of the pull request. Otherwise the author of the pull request writes the rules for the review. If the pull request changes `AGENTS.md`, the agent reviews that change as a part of the diff.
- The agent does not run code from the pull request.

In this version a developer starts each review by hand, and chooses the pull request. The developer is responsible for reading the pull request first, so the agent does not filter pull requests by author.
When we add triggers, such as a label or a comment, the trigger controls which pull requests get a review. The agent does not.

## Network

The network is mediated, with an allowlist, as for `dis-debug` in [RFC 0002](0002-dis-debug-agent-image.md#network). This is different from RFC 0001.
The agent can read private repositories, and an instruction in a pull request can try to make it send private code to another host. The allowlist limits where it can send it.

The rule for the list: a host is on it when a review needs it, and when nobody else can run a server on it that logs what it receives. The manifest gives each host with a comment.

| Hosts | What the agent uses them for |
|---|---|
| `github.com`, `*.github.com` and `*.githubusercontent.com` | `git` and `gh`: the pull requests, code, issues, CI runs, and the release notes of most dependencies |
| The hosts of the model providers | The harnesses |
| `learn.microsoft.com`, `docs.github.com`, `prometheus.io`, `grafana.com`, `kubernetes.io`, `*.sigs.k8s.io`, `fluxcd.io`, `opentelemetry.io`, `www.envoyproxy.io`, `gateway.envoyproxy.io`, `linkerd.io`, `kyverno.io`, `cert-manager.io`, `doc.traefik.io` and `docs.altinn.studio` | Reference docs for Azure, GitHub Actions, and the components that DIS runs. A web search runs at the model provider, but the agent must reach a page to read it |
| `registry.terraform.io` and `developer.hashicorp.com` | Terraform provider and module versions, their docs and upgrade guides |
| `registry.npmjs.org` | The versions, metadata and readmes of npm packages, for the console UI. The website, `www.npmjs.com`, refuses clients that are not browsers |
| `proxy.golang.org`, `pkg.go.dev` and `go.dev` | The versions and docs of Go modules, and the release notes of Go |
| `*.github.io`, `charts.jetstack.io`, `helm.linkerd.io` and `valkey.io` | The Helm charts that the `HelmRepository` sources in `gitops-manifests` pin, at the old and the new version |
| `ghcr.io`, `mcr.microsoft.com`, `*.data.mcr.microsoft.com`, `registry-1.docker.io`, `auth.docker.io`, `production.cloudfront.docker.com`, `hub.docker.com`, `quay.io` and `*.quay.io` | The digest and labels of an image that a change pins, with anonymous pulls |

Hosts that are left out:

- `altinncr.azurecr.io`: it needs an Entra token, and the agent has no Entra access.
- `registry.k8s.io`: it redirects to Google Cloud and Amazon S3 storage, where anyone can host content.
- `sum.golang.org` and `releases.hashicorp.com`: the agent does not build Go or download Terraform providers.
- `*.azurewebsites.net`, `*.azurecontainerapps.io`, `*.grafana.azure.com` and other wildcards where anyone can run a server.
- Package registries for tools, such as PyPI: the agent does not install tools during a session.

The allowlist does not stop every leak:

- `proxy.golang.org` and `pkg.go.dev` break the rule. A request for a module on any domain makes the proxy fetch from that domain, so the agent can send data to any host through them. We accept this, because the agent must check Go dependency updates, and the developer reads the pull request first.
- The token can comment on pull requests as the developer, also on public ones. GitHub is therefore a way out for private code, and only the instructions stop it. See [GitHub access](#github-access).

When the network refuses a host, the agent does not work around it. It tells the developer the host, what it wanted from it, who can put content on it or read its request logs, and a narrower host if one would do. The developer decides whether to add the host. See [Instructions and skills](#instructions-and-skills).

`metadata.google.internal` stays denied.

## Instructions and skills

| File | Content |
|---|---|
| `instructions.md` | The repositories, the rules in this RFC, the GitHub commands that the agent may use, and what to do when the network refuses a host |
| `skills/review/SKILL.md` | The review loop: collect the pull requests, the linked issues and RFCs, the `AGENTS.md` files and the CI runs. Read the diff in context. Check each finding against the code. Write the pending review |

When the network refuses a host that the agent needs, the instructions say:

- Do not work around it with another host, a mirror, a proxy, or a service that fetches for the agent.
- Tell the developer at once: the host, and the URL without its query string or anything from a private repository; what the agent wanted from it, and what the review misses without it; who can put content on the host or read its request logs; and a narrower host if one would do.
- Carry on with what the agent can reach, and list the refused hosts in the review body under what the agent did not check.

The implementation pull request contains the text of the instructions and the skill.

## Runtime

| Setting | Value |
|---|---|
| Size | 2 CPUs, 4 GiB memory and a maximum of 20 GiB disk |
| Network | Mediated, with an allowlist. See [Network](#network) |
| Harnesses | Claude Code by default. Codex is optional |
| Secrets | The GitHub login `dis-review` through the review App. No other secrets |
| Variants | `agent.yaml`, and `nested` and `nested-build` variants to try the image |
| Clones | Nothing at boot |

## Implementation

1. An owner of `dis-way` makes the review App with the permissions above, and installs it on `dis-way`. An owner of the `Altinn` organization approves the installation on `Altinn/altinn-platform`.
2. Write the instructions and the `review` skill, with the GitHub commands.
3. Add the agent definition and the variants, and add the brief to the [README](../README.md).
4. Give the image workflow to a developer as a patch.
5. Try the agent on some merged pull requests, and compare its findings with the reviews of the team.

# Drawbacks
[drawbacks]: #drawbacks

- The team must maintain one more image, one more workflow and one more GitHub App.
- The agent does not run the code, so it cannot confirm a bug with a test. It can be wrong, and a person must check each comment.
- A review from the agent can make a reviewer read less carefully.
- If CI does not check something, such as a missing test, the agent does not find out by running it.
- The content of the pull request goes to the model provider. This includes pull requests in private repositories.
- The token can approve, comment and close as the developer. Only the instructions and the developer stop this. See [GitHub access](#github-access).
- The agent can read private repositories. An instruction in a pull request can make it send private code out, through a comment as the developer or through the Go module proxy, if the developer does not see the instruction first.
- With the allowlist, the agent cannot read a page on a host that is not on the list, such as the release notes of a project with its own website. The developer adds the host, or reads the page.

# Rationale and alternatives
[rationale-and-alternatives]: #rationale-and-alternatives

A pending review puts the findings in the correct place on the pull request, and a person still decides what to publish.
CI already runs the tests, lint and format checks, so a small image that only reads is enough, and it starts fast.

| Alternative | Why we did not select it |
|---|---|
| A variant of `dis-dev` | `dis-dev` can push. A review agent must have less access, so it needs its own definition |
| Run the checks and tests in the agent | It needs the full toolchain in the image, and it does the work of CI again. CI is the control for these failures |
| Submit the comments directly | A person must decide what is published in the name of the team |
| A report in the session only | The developer must copy each finding to the correct line by hand |
| The App posts as its own bot | Only the user that created a pending review can submit it. A bot review must be published at once, without a person |
| Use the App of `dis-dev` | Its token can push. The review App limits the agent to read and pull requests, and the instructions are a second control |
| Start a review from a pull request event | It needs more decisions about trust and cost. We start with interactive use |
| Filter pull requests by author in the agent | The person or the trigger that starts the review chooses the pull request. The agent only reviews |
| Install the App only on public repositories | We also want reviews of private repositories. The developer reads the pull request first |
| Open network access, as in RFC 0001 | The agent reads private repositories, and an instruction in a pull request could send their content to any host. Most release notes are on GitHub or on the hosts in the allowlist |
| Leave out the Go module proxy | The agent could not check Go dependency updates. We accept that the proxy can fetch from any domain |

# Prior art
[prior-art]: #prior-art

- [RFC 0001](0001-dis-dev-agent-image.md) specifies `dis-dev`. This RFC uses the same structure, base image, harnesses and GitHub App device flow.
- [RFC 0002](0002-dis-debug-agent-image.md) specifies `dis-debug`, an agent that only reads, with a small image.
- GitHub documents [pending reviews in the REST API](https://docs.github.com/en/rest/pulls/reviews#create-a-review-for-a-pull-request). A review without `event` stays pending.

# Unresolved questions
[unresolved-questions]: #unresolved-questions

To resolve before we accept this RFC:

- Who makes the review App, and in which organization does it live?
- Who in the `Altinn` organization approves the installation on `Altinn/altinn-platform`?

To resolve during the implementation:

- What is the client ID of the review App?
- Does the App need more permissions, such as Checks, to read all CI results?
- Do the `gh` commands for pending reviews work with the token of the App?
- Which hosts does a review need? The list in [Network](#network) is a first guess: change it when reviews show that a host is missing or not used.

To resolve before a review can start without a person:

- Can the network mediation of agentctl allow only some methods and paths on `api.github.com`, such as `POST .../reviews` without `event`, and `DELETE` of a pending review? We ask the owners of agentctl.

# Future possibilities
[future-possibilities]: #future-possibilities

- Start a review from a label or a `/review` comment on a pull request. The trigger controls which pull requests get a review, for example only pull requests from team members and not from forks. This needs the filter on GitHub methods and paths first.
- A filter in agentctl that allows only the GitHub requests for a pending review. Then the token cannot approve or comment, whatever the instructions say.
- Use a different harness or model for the review than for the change. For example, Codex reviews a pull request from `dis-dev`.
- Review each draft pull request from `dis-dev` automatically, before a person reviews it.
- Measure how many comments from the agent the developers keep, and use the result to improve the skill.
