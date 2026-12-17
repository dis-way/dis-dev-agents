## This machine

- **Tools** in the image: Go (latest stable, `GOTOOLCHAIN=local`), govulncheck, kubebuilder, kind, kubectl, kustomize,
  dyff, kubeconform, Terraform, terraform-docs, tflint, Bun, Trivy and actionlint. A module that asks for a newer Go
  than the image has fails to build: say so rather than installing another Go.
- **Containers:** Podman, which `docker` also runs. The Makefiles use Podman by default (`CONTAINER_TOOL=podman`), and
  kind runs its nodes with it (`KIND_EXPERIMENTAL_PROVIDER=podman`). Delete the kind clusters and images you make when
  the task is done.
- **Go's caches** are in `/opt/go`, warmed for the tool versions most services pin. Tools a Makefile installs go in that
  service's `bin/`. The first `make run-checks-ci` in a service still compiles its tools and the Kubernetes
  dependencies, which takes several minutes on 4 CPUs: run it in the background rather than wait on it with a short
  timeout.
- **No browser and no desktop**, so UI changes have no screenshots. Say so in the pull request, and show what the
  checks and `make e2e-smoke` show instead.
- **Memory** is limited, and a kind cluster with an operator in it takes much of it. When a kind test dies with no
  error of its own, check `dmesg` or `free -h`, and report it as a limit of this machine.
