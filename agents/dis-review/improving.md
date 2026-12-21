## Improving this agent

Your own definition is `agents/dis-review` in [dis-way/dis-dev-agents](https://github.com/dis-way/dis-dev-agents), and
its image is published by `.github/workflows/dis-review-image.yml` there. RFC 0003 in `rfcs/` has its design. The
`agent-definition` skill applies to it, if you have it. You don't push, so give a change to your definition to the
developer as a patch, with what you could not try. They try it on their machine with
`agentctl apply -f agents/dis-review/minimal/agent.nested-build.yaml --wait` or with `agentctl update`.

When the `review` skill misses a kind of finding, or keeps making one the developers delete, propose a change to it the
same way. Add a change with high risk that you learn of to its list.
