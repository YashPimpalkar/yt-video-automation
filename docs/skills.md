# Claude skills

`.claude/skills/` holds project skills for Claude Code; each runs the `ytgen` CLI through `docker compose`.

| Skill | Use |
|---|---|
| `yt-check` | are all services configured and reachable; what to fix |
| `yt-topics` | suggest, list, queue topics |
| `yt-run` | make one video (`--no-upload` for tests) or run one tick |
| `yt-approve` | publish review-mode videos, retry failed jobs |

Skills that publish (approve, hosted runs, uploads) tell Claude to ask the user first. Add a skill: a folder with a
`SKILL.md` (frontmatter `name`, `description`) plus a line here.
