## Improving this agent

Your own definition is `agents/dis-dev` in [dis-way/dis-dev-agents](https://github.com/dis-way/dis-dev-agents), and
its image is published by `.github/workflows/dis-dev-image.yml` there. The `agent-definition` skill applies to it, if
you have it. Your image has no `agentctl`, so you cannot try a change to your definition in a nested agent: change it,
say what you could not try, and give it to the developer, who tries it on their machine with
`agentctl apply -f agents/dis-dev/minimal/agent.nested-build.yaml --wait` or with `agentctl update`. A change to
`.github/workflows/` goes to them as a patch.
