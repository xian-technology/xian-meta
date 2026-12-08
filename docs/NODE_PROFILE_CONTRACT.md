# Node Profile Contract

The Xian CLI and the CometBFT deployment role validate the same versioned node
profile. The schema lives in `xian-cli/src/xian_cli/profile_contract.py`.
`xian-deploy` packages an identical copy as its Ansible filter. A deployed
role needs only Ansible and Python on the controller. Its CI compares the
filter with a pinned CLI revision. Both consumers run
[`node_profile_v1.json`](../tests/fixtures/node_profile_v1.json) at their
profile-loading boundary.

## Schema 1

An input is a JSON object with `schema_version` set to the integer `1`
and nonempty string values for `name`, `network`, and `moniker`.
`true`, `false`, and `1.0` are invalid versions. Boolean settings use
JSON booleans. Integer fields reject floats, strings, and booleans.
Ports are integers from 1 to 65535. Polling intervals represented as
numbers are positive and finite. For example, `0.5` is a numeric interval
and `"0.5"` is a string.

Unknown profile fields and unknown keys in `p2p`, `genesis`, `services`,
and `advanced` are rejected with their field path. `p2p.seeds` and
`p2p.persistent_peers` are arrays of nonempty strings. A genesis override
either identifies a source or selects a named bundle. The embedded
`node_release_manifest` is an object governed by the separate release
provenance contract. The consumers validate its contents when selecting and
verifying a node image.

An omitted optional field uses the consumer’s default. Explicit `null`
is allowed only in nullable fields, such as `node_release_manifest`,
`simulation_max_chi` and unset local references. An explicit `null` in
a service enablement flag, port, or polling interval is invalid.
The CLI can read a minimal profile and fill in missing sections and defaults.
A registry profile supplies `node_integrated_image` together with
`node_image_mode: "registry"`.

The BDS pool minimum cannot exceed its maximum. The application log file
size cannot exceed the total retention budget. These checks use the
default pool sizes (1 and 10) and log budgets (50 MiB and 250 MiB) when a
limit is absent.

## Remote Deployment

Generate a complete registry profile with the CLI for use with Ansible.
The deploy role also requires the intended operator and block policies and
the P2P, BDS, dashboard, monitoring, CometBFT, and metrics sections.
IntentKit and DEX automation are local stack services and must be disabled
for remote deployment.

BDS connection overrides can be set for local stack use. Leave them at
their defaults in a remote profile and configure the connection in deployment
inventory. Deploy-owned bindings, credentials, and trusted release pins
belong to inventory or vault. Profiles store key references. The chain fee
policy belongs to genesis.

To change the contract, update the schema and the shared fixtures, validate
both consuming repos, and sync the Ansible filter byte-for-byte with the
CLI source. Change the version for incompatible document shape changes.
