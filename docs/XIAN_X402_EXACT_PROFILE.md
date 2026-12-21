# Xian x402 Exact Payment Profile

The experimental `xian:<chain_id>` network profile supports x402 v2 exact
payments in `currency` or any XSC-006 fungible token with exact transfers. It uses a registered payer's active account
proof. The reference implementation lives in `xian_py.x402` and
`examples/x402_exact`, with localnet coverage in `xian-stack`.

The buyer pins the chain, asset, settlement contract, resource and maximum
price. Pin the payee as well when the recipient is known. Before signing,
read the current account record and `<asset>.permit_nonces:<payer>` from a
trusted node. An absent nonce starts at zero. Use the deployed contract
name as `asset`. Token symbols and mutable metadata cannot identify an asset.
The price is denominated in that token. The facilitator pays transaction
fees in XIAN.

## Payment Requirement

The server advertises one or more accepted payment options. The example emits
one fixed-price option:

```json
{
  "x402Version": 2,
  "accepts": [
    {
      "scheme": "exact",
      "network": "xian:xian-local-1",
      "asset": "currency",
      "amount": "0.001",
      "maxAmountRequired": "0.001",
      "payTo": "<seller account>",
      "resource": "https://api.example.test/data",
      "settlementContract": "con_x402_settlement",
      "description": "Paid API request"
    }
  ],
  "extensions": {
    "payment-identifier": {
      "required": true
    }
  },
  "error": ""
}
```

Amounts are canonical decimal strings. Floats are not part of the wire format.

## Payment Payload

The client retries the request with `PAYMENT-SIGNATURE` containing base64 JSON:

```json
{
  "x402Version": 2,
  "scheme": "exact",
  "network": "xian:xian-local-1",
  "asset": "currency",
  "amount": "0.001",
  "payTo": "<seller account>",
  "resource": "https://api.example.test/data",
  "payer": "<buyer account>",
  "paymentId": "pay_<random>",
  "deadline": "2026-05-07 12:30:00",
  "settlementContract": "con_x402_settlement",
  "accountProof": "<base64 hybrid proof>",
  "permitNonce": 0,
  "extensions": {
    "payment-identifier": {
      "id": "pay_<random>"
    }
  }
}
```

## Signing and settlement

`construct_payment_message` prefixes `xian-x402-exact-v1` and appends the
colon-separated lowercase SHA3-256 digests of the following fields in order.
Each digest covers the UTF-8 bytes of `s:` followed by the field text.

1. x402 version, scheme, network and asset
2. canonical amount, recipient, resource and payer
3. payment ID, UTC deadline and settlement contract

The buyer uses that message as the context of a `xian-permit-v3` approval
for exactly the offered amount, naming the settlement contract as spender.
`accountProof` carries the full binary signature frame in base64. The
facilitator gets the account record from its trusted node for preflight
verification. The payer never supplies verification keys.

The facilitator checks `supports_token(token_contract)` on the configured
settlement contract. Settlement repeats this check for the XSC-006 `permit`
signature, including `context`, and XSC-001 `transfer_from` and `balance_of`.
These checks establish interface compatibility. Sellers must still choose
which token implementations to trust.

The settlement contract checks the network, version, scheme, amount,
deadline and contract identity. It reserves `payments[token_contract, payment_id]`
before calling the selected token. It reconstructs the context and calls
the token's `permit` with the proof encoded in lowercase hex.
Only the named spender can submit this contextual permit. The VM checks
both active signatures against the current registry epoch.

In the same transaction the contract spends the allowance with
`transfer_from` and checks the payer and recipient balance changes against the
signed amount before emitting `X402PaymentSettled`. A failed or inexact
transfer rolls back the payment record, allowance and nonce. The seller should wait for
confirmed settlement before delivering the resource and use the same
signed payload for retries. Scope receipt lookups to the asset and payment
ID. Concurrent purchases from the same account on the same token must
coordinate permit nonces. Rotation invalidates unsubmitted proofs.

## Compatibility

Use the current settlement deployment and SDK together. Each token keeps its
own nonce sequence, and payment IDs are unique per token on each settlement
contract. An offline proof check alone cannot establish that funds moved,
that the token supports permits or that a permit nonce is still available.
