# @eg-aa/contracts

Type-only package. Import with `import type`; there is no runtime code.

| Import                 | Content                                                               |
| ---------------------- | --------------------------------------------------------------------- |
| `@eg-aa/contracts`     | Types of our own REST API (`src/api.d.ts`, written by hand)           |
| `@eg-aa/contracts/ait` | Generated from `specs/ait-openapi-v0.9.yaml` (AIT forecast service)   |
| `@eg-aa/contracts/imc` | Generated from `specs/imc-openapi-v0.3.1.yaml` (IMC trading platform) |

When a partner team publishes a new contract version, replace the file in `specs/` and run:

```sh
pnpm contracts:generate
```

Breaking changes then show up as type errors in the clients instead of failing at integration time.
