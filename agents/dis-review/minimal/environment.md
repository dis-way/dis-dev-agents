## This machine

- **Tools:** git, gh, jq, yq, make, Node.js and Python, from the base image and this one. No Go, Terraform, kind,
  containers, `kubectl` or linters: you read code, manifests and CI results, you don't build, test or lint.
- **Network:** an allowlist of GitHub, the model providers, reference docs (Microsoft Learn, GitHub Docs, Kubernetes,
  Flux, HashiCorp and the components DIS runs), the Terraform, npm and Go module registries, Helm chart repositories,
  and the GHCR, MCR, Docker Hub and Quay registries. `agent.yaml` lists them. Any other host, a package registry for
  tools such as PyPI included, is refused. There is no `crane` or `skopeo`: read a registry with `curl` and its
  anonymous token, such as `https://ghcr.io/token?scope=repository:<owner>/<image>:pull`, and the Go proxy with
  `curl https://proxy.golang.org/<module>/@v/list`.
- **Disk:** 20 GiB. Clone with `--filter=blob:none` when you need history, and remove the clones and worktrees of a
  review when it is done.
