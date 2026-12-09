# Ledger, identities and the object store

## Layout of a gate directory (`--home`, default `.avag`)

    ledger.jsonl        the append-only hash chain; the only source of truth
    objects/<id>/...    every judged sample and every accepted mutant, stored under its content address

## Identities

| Thing | Identity |
| --- | --- |
| Sample | SHA-256 of the canonical list of `[relative path, SHA-256 of file]` pairs. A single file and a directory holding only that file are the same sample. File modes and empty directories are not part of it; symlinks are refused. |
| Suite | SHA-256 of its canonical `spec`: command, suite tree, pinned paths with their tree hashes, timeout, repeats, memory limit, verifier executable hash, sandbox hash, util-linux version, platform. The full `spec` is written into each policy record. |
| Record | SHA-256 of its canonical line. The head of the ledger is the identity of its last record. |
| Manifest | SHA-256 of the canonical sorted list of released sample ids: the name of a dataset snapshot. |

Canonical JSON is RFC 8785 restricted to the subset on which Python's `json` output coincides with it: no floats,
ASCII keys, integers below 2^53. The coincidence holds by construction and was not run against the RFC's test
vectors, which exercise floats. Rates and probabilities are integers in parts per billion.

## Records

Every line has `seq` (its position), `prev` (identity of the previous record, 64 zeros for the first), `ts`
(the writer's clock, or `SOURCE_DATE_EPOCH` if set; not evidence) and `kind`.

| kind | Written by | Fields |
| --- | --- | --- |
| `policy` | `policy` | `suite`, `generator`, `basis` (`canary` or `reference`), `min_precision`, `alpha`, `audit_alpha`, `audit_n`, `limits`, `spec`, `version` |
| `verdict` | `check` | `suite`, `generator`, `sample`, `exit_codes` (one per run until the first failure; `null` is a timeout), `accepted` |
| `calibration` | `calibrate` | `suite`, `n`. Its identity seeds the mutants that follow. |
| `canary` | `calibrate` | `suite`, `cal`, `draw`, `parent`, `op`, `mutant`, `exit_codes`, `accepted`, `confirmed` (`true`: the reference calls it wrong; `false`: correct, not counted; `null`: no reference), `oracle` |
| `draw` | `audit` | `suite`, `generator`, `pool` (`pending` or `released`), `upto`, `size`, `n`. Its identity seeds the sample. |
| `audit` | `audit` | `suite`, `generator`, `draw`, `pool`, `upto`, `size`, `n`, `wrong` (ids), `oracle` or `labels` (hash), `falsified` |
| `release` | `release` | `suite`, `generator`, `basis`, `candidates`, `accepted`, `wrong_bound`, `precision_lower`, `released`, `manifest`, and `canaries` + `eps_upper` (canary basis) or `audit` + `share` (reference basis) |
| `report` | `report` | `suite`, `generator`, `manifest`, `metric`, `value`, `limit`, `violated` |
| `seal` | any write with `--key` | `key` (SHA-256 of the DER public key), `sig` (Ed25519 over `avag-seal-v1\n` + previous head, base64) |

A release or audit record contains only what `avag verify` can recompute from the records before it. A line is at
most 65,535 bytes, which caps an audit at 400 samples.

## Verification

`avag verify` needs at least one anchor and then checks, in order: the chain (canonical form, position, link); the
pinned head, the witness file and the final seal, as given; every release and audit decision, recomputed from the
preceding records. `--deep` adds the object store (every object re-hashed) and the canaries (every mutant
regenerated from parent, operator, calibration seed and draw index).

What each anchor proves:

| Anchor | Detects edits | Detects forged continuation | Detects rollback |
| --- | --- | --- | --- |
| `--head H` | yes | yes | yes, if `H` is current |
| `--pubkey` | yes | yes, without the private key | no |
| `--witness` | yes | yes | yes, if the witness is out of the writer's reach |

## Operational notes

- One writer per gate directory. Appends take an exclusive `flock`; `check` and `release` re-read the ledger.
- Choose `--timeout` close to the verifier's real running time. A mutant that loops forever costs one timeout.
- `{file}` in `--cmd` is the sample's only file; on a sample with several files it fails closed.
- The sandbox needs unprivileged user namespaces and util-linux (`unshare`, `mount`, `findmnt`, `pivot_root`,
  `prlimit`). On Ubuntu 23.10 and later they are restricted by AppArmor; see the CI workflow for the sysctl.
- Seals need OpenSSL 3. Create a key pair with
  `openssl genpkey -algorithm ed25519 -out gate.key && openssl pkey -in gate.key -pubout -out gate.pub`.
