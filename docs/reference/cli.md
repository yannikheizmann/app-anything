# Command line reference

Generated from the operation modules; do not edit. Run `app-anything docs` to refresh.

## app-anything check <project>

Run the rule catalogue against a project

- `project`: Project root.
- `--target`: Also assess these targets.
- `--phase`: static, dynamic or all.
- `--release`: Apply release-level severities.
- `--rule`: Run only these rules.
- `--fail-on`: Lowest severity that fails.
- `--effective-config`: Print the merged manifest with provenance.

## app-anything create <package> <creator> <target>

Build installable artifacts from a package

- `package`: Package directory built by pack.
- `creator`: Creator id, like 'web'.
- `target`: Target to build for.
- `--out`: Directory that receives the artifacts.

## app-anything describe

Describe capabilities, creators, rules, schema and format versions

- `--section`: capabilities, creators, rules, schema or formats.

## app-anything dev <project>

Run the app under the contract and serve it locally

- `project`: Project root.
- `--no-browser`: Do not open a browser window.

## app-anything docs <project>

Regenerate the generated documentation

- `project`: Repository root to write docs into.

## app-anything doctor

Report host readiness for every creator target

- `--target`: Check readiness for these targets only.

## app-anything explain <topic>

Explain a rule, capability, error code or contract clause

- `topic`: Rule id, capability id, error code or contract clause.

## app-anything init <project>

Detect the project and write app-anything/manifest.json

- `project`: Project root.
- `--answer`: Resolve a question, like 'id=com.example.app'.

## app-anything pack <project>

Build a deterministic .aapkg package from the project

- `project`: Project root.
- `--out`: Package directory; defaults to dist/<id>-<version>.aapkg.
- `--zip`: Also write a deterministic .aapkg.zip archive.
- `--allow-errors`: Package even when checks find problems.
- `--dynamic`: Run dynamic rules before packing.

## app-anything probe <project>

Run one sandboxed host session and report contract violations

- `project`: Project root.

## app-anything upgrade <project>

Migrate the manifest to the current format version

- `project`: Project root.
- `--dry-run`: Show the target version without writing.

