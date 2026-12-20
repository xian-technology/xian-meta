# IntentKit Stack Integration

Run `xian network localnet start --intentkit` to attach IntentKit to a
native Malachite localnet. Plain localnet startup has no Docker dependency.

## Ownership and lifecycle

- `xian-cli` passes the enable flag and optional frontend and API port
  overrides to the stack when starting the localnet.
- `xian-stack` creates a separate Compose project for the localnet home.
  It derives `intentkit/stack.env` under that home from the fork's
  `.env.example`, operator settings and the running node's chain identity.
  Before reporting success, it verifies the first validator's identity
  from the API container.
- `xian-intentkit` owns the Compose services, app settings, scheduling
  and indexed event delivery. The stack layers local port, SDK and
  networking settings over the fork's Compose file.

Stopping the localnet stops the containers and retains their volumes and
encryption keys.

## Event delivery

The `xian-events` service subscribes with `xian.event='Tx'`. A matching
`xian/event/Tx` notification identifies the contract, event name and
committed height. For example, a successful transfer can wake the
`currency.Transfer` trigger. The service reads indexed events through
that height and tracks its position for replay. Enable BDS for indexed
event delivery. Basic wallet and transaction flows only need RPC access.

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

The adapter writes these settings to the selected network slot in the
localnet home's `intentkit/stack.env`.
