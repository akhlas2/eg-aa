# Threat models

Data-flow diagrams and threats of eg-aa (OWASP Secure-by-Design process, step 5). The results are
in `docs/security-concept.pdf` (v2); this folder holds their single source.

| File                      | What                                                                                     |
| ------------------------- | ---------------------------------------------------------------------------------------- |
| `model.mjs`               | The source: elements, trust boundaries, flows and threats of all five diagrams           |
| `build.mjs`               | Generator, no dependencies: `node docs/threat-models/build.mjs`                          |
| `eg-aa.threat-model.json` | OWASP Threat Dragon 2 model (generated): five diagrams with all threats attached         |
| `threats.csv`             | All threats, one row each (generated): category, mitigation, ASVS, decision, test        |

The generator also writes the TikZ diagrams and table rows in `docs/figures/dfd/`, which
`security-concept.tex` includes. Never edit generated files; change `model.mjs` and run the
generator, then rebuild the PDF (`cd docs && latexmk -pdf security-concept.tex && latexmk -c`).

## Diagrams

| Key       | Prefix | Method  | Shows                                                                   |
| --------- | ------ | ------- | ----------------------------------------------------------------------- |
| `system`  | S      | STRIDE  | Level 0: eg-aa as a whole, Infra platform, partners, trust boundaries   |
| `login`   | L      | STRIDE  | Level 1: own login (D14), access guard (D13), account admin jobs        |
| `trading` | P      | STRIDE  | Level 1: forecast job and trading job, stored position (D16, D21, D22)  |
| `billing` | B      | STRIDE  | Level 1: member billing from L1/L2 values, versioned statements         |
| `privacy` | PR     | LINDDUN | Where personal data flows: members, API, jobs, partners, dash0          |

Element IDs follow the C4 views (`docs/diagrams/README.md`). Every threat names the ASVS 5.0
requirements (`docs/security/asvs-l1.csv`), the decision that implements it (D1 to D22 in
`docs/architecture.pdf`), its threat in security concept v1 (T1 to T20) and a negative test.
Status is the status of the mitigation in the code: `done`, `partly` or `missing` (planned).

## Threat Dragon

Open `eg-aa.threat-model.json` in OWASP Threat Dragon 2 (desktop app, or the web app with a local
session). The file is generated in the Threat Dragon 2.2 format; Threat Dragon 2.6.2 opens it
(checked on 10 December 2026). The positions follow the PDF figures, spread out because Threat
Dragon writes labels larger: names are wrapped over several lines, each shape is sized to its text,
lines are straight through their bend points, and `tdpos` in `model.mjs` moves a flow label where
the middle of the line is crowded. If the app shows something wrongly, fix the generator
(`tdDiagram` in `build.mjs`), not the JSON. Changes made in Threat Dragon are overwritten by the
next generator run; carry them over into `model.mjs`.

A shape or line is red in Threat Dragon while it has at least one open threat (our `partly` or
`missing`). After regenerating, reopen the file in Threat Dragon before exporting pictures: an
already open model keeps the old state.
