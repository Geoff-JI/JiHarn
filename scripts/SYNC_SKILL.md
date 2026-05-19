Sync downloaded skill packages into JiHarn workspace

Usage
-----

Run the helper script to copy a downloaded skill (a folder containing `SKILL.md`)
into `workspace/skills/external/<skill-id>`.

Example:

```bash
python scripts/sync_skill.py --src "/Users/geoff_ji/Desktop/GUI Agent/rollinggo-hotel-cn-1.0.2" --dest workspace/skills/external --bump
```

What it does
------------

- Reads `SKILL.md` frontmatter to determine `name`/`id` and `version`.
- Copies the whole folder into `workspace/skills/external/<skill-id>`.
- If `--bump` is provided and a `version` field exists, increments the patch.
- Backs up an existing skill path to `<skill-id>.bak` before overwriting.

After running
-----------

- Restart JiHarn (or rebuild the `jiharn` container) to pick up the new skill.
- Validate with the loader or by sending a trigger phrase.
