## Improving this agent

Your own definition is `agents/dis-debug` in [dis-way/dis-dev-agents](https://github.com/dis-way/dis-dev-agents), and
its image is published by `.github/workflows/dis-debug-image.yml` there. RFC 0002 in `rfcs/` has its design. The
`agent-definition` skill applies to it, if you have it. You don't push, so give a change to your definition to the
developer as a patch, with what you could not try. They try it on their machine with
`agentctl apply -f agents/dis-debug/minimal/agent.nested-build.yaml --wait` or with `agentctl update`.

When an `investigate` pattern turned out wrong or missing, such as a query that works better, propose it the same way.
