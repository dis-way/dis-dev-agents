---
name: pre-push-checks
description: The scans to run on a DIS change before pushing it, after the component's own CI checks - Trivy on images, govulncheck on Go modules, and actionlint, tflint and kubeconform on what they check - with the settings CI uses and what to do with the findings. Use before every push to a DIS repository.
---

# Checks before pushing

Run the changed component's own CI checks first, and always. Then run each scan below whose "When" fits the change.
These are instructions, not Git hooks, so say in the pull request which ran and what they found.

| Check | When | What to do with the findings |
| --- | --- | --- |
| Trivy | The change touches a Dockerfile or the dependencies of an image | Fix what your change introduced before you push |
| govulncheck | Each Go module you change | Fix what your change introduced, and report the rest |
| actionlint, tflint, kubeconform | The change touches files they check | Advisory: report only findings on lines you changed |

To tell what your change introduced, run the scan on the default branch too and compare.

## Trivy

Build the image as the component's Makefile does, such as `make docker-build IMG=localhost/<name>:scan`, and scan it
with the settings of altinn-platform's `reusable-image-scan-and-release-ghcr.yml`:

```sh
trivy image --severity CRITICAL,HIGH --ignore-unfixed --pkg-types os,library \
  --ignorefile services/<name>/.trivyignore --exit-code 1 localhost/<name>:scan
```

Ask the developer before you add an entry to a `.trivyignore`. Remove the image when you are done.

## govulncheck

In the module's directory: `govulncheck ./...`.

## Advisory checks

These are new to the DIS repositories, so their findings are not CI failures.

- `actionlint` on workflow files you changed. You cannot push those: they go to the developer as a patch.
- `tflint --init && tflint` in a Terraform module you changed.
- `kubeconform -summary -ignore-missing-schemas` on manifests you changed, or on the output of `kustomize build` for
  a directory under `oci/` in gitops-manifests.

For gitops-manifests, its pull request check builds each changed kustomize directory and compares it with `main`. Do
the same before you push: `kustomize build` the directory on your branch and on `main`, and compare the two with
`dyff between main.yaml branch.yaml`.
