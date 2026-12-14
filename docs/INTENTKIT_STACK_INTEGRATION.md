# IntentKit Stack Integration

## Goal

Integrate `xian-intentkit` cleanly into the Xian technology stack without
turning it into another repo-local subsystem of `xian-stack`.

The design constraint is important:

- `xian-intentkit` is its own product and repo
- it changes independently
- the Xian stack should manage it without copying its internals

## Ownership

### `xian-intentkit`

- owns its own Compose topology
- owns its own app env contract
- owns its own backend, frontend, and channel services
- remains consumable outside the Xian node stack

### `xian-stack`

- owns the adapter layer
- owns the generated env handoff for stack-managed runs
- owns the published local ports for stack-managed runs
- owns backend start/stop/status/endpoints/health integration

### `xian-cli`

- owns the operator-facing flags and node-profile fields
- persists whether stack-managed `xian-intentkit` is enabled for a node profile
- passes that posture into the `xian-stack` backend

## Integration Contract

The stack-managed integration uses these principles:

1. `xian-stack` does not copy `xian-intentkit` services into its own main
   Compose file.
2. `xian-stack` runs `xian-intentkit` as a separate Compose project with a
   thin stack-owned override file.
3. `xian-stack` generates `xian-intentkit/deployment-v4/stack.env` from
   `xian-intentkit/.env.example`, current operator env, and stack-derived Xian
   values.
4. `xian-cli` stores only the operator-level posture in the node profile:
   enabled flag, network slot, and published ports.

That preserves repo independence and keeps merge pressure low when the upstream
IntentKit repo changes.

## Development lifecycle

The stack layers its port, SDK and networking settings over the fork's root
Compose file. The API owns scheduling. The `xian-events` service delivers
indexed events. Stack health requires both services, the frontend, database,
Redis and object storage. The Docker stack uses project
`xian-intentkit-stack-v4` by default, with separate v4 volumes.

For native development, `xian network localnet start --intentkit` selects
`xian-localnet` and uses the first validator's verified RPC identity. Each
home has its own Compose project and `intentkit/stack.env`. The stack stops
the containers with the localnet and retains volumes and encryption keys.
Plain localnet startup has no Docker dependency.

## Network Slot Mapping

The adapter accepts `xian-mainnet` and `xian-localnet`. Private and native
development networks use `xian-localnet`. The running node supplies its chain
identity. A network slot alone does not establish a public endpoint.

## Pricing Contract

USD pricing is deployment-specific, not baked into the stack.

The stack adapter passes through these deployment values:

- `XIAN_INTENTKIT_PRICE_STRATEGY`
- `XIAN_INTENTKIT_PRICE_FIXED_USD`
- `XIAN_INTENTKIT_PRICE_SOLANA_MINT`
- `XIAN_INTENTKIT_PRICE_MARKET_URL`

The adapter writes those into the selected network slot inside
`xian-intentkit/deployment-v4/stack.env`.

This keeps `xian-intentkit` generic while still allowing the live Xian network
deployment to use the bridged Solana token for pricing.

## BDS Note

Basic Xian wallet and transaction flows only need RPC reachability.

Indexed Xian features inside `xian-intentkit` are strongest when the node has
BDS enabled, because event and indexed-transaction paths rely on the ABCI query
surface exposed by that posture.
