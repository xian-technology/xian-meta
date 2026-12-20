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

The `xian-events` service shares one subscription per distinct network,
contract, event and set of indexed filters. An incoming payment task might
subscribe with `xian.event='Tx' AND Transfer.contract='currency' AND Transfer.to='bob'`.
A matching notification wakes readers for that subscription. Each task
reads the matching BDS events through the reported height and stores its
own replay cursor. The cursor advances past scanned nonmatches even when
the page has no items.

Enable BDS and use a node with native event predicates and `/event_page`
together with a Python SDK that exposes `event_page`. Both live and replay
paths require server-side filtering. Cooldowns and DEX price thresholds
remain task-specific. Basic wallet and transaction flows only need RPC access.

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
