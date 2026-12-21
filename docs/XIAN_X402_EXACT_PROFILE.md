# Xian x402 Exact Payment Profile

The experimental `xian:<chain_id>` network profile supports x402 v2 exact
payments in native `currency`. It uses a registered payer's active account
proof. The reference implementation lives in `xian_py.x402` and
`examples/x402_exact`, with localnet coverage in `xian-stack`.

The buyer pins the chain, asset, settlement contract, resource and maximum
price. Pin the payee as well when the recipient is known. Before signing,
read the current account record and `currency.permit_nonces:<payer>` from a
trusted node. An absent nonce starts at zero.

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

The settlement contract checks the network, version, scheme, asset, amount,
deadline, contract identity and unused payment ID. It reconstructs the
context and calls `currency.permit` with the proof encoded in lowercase hex.
Only the named spender can submit this contextual permit. The VM checks
both active signatures against the current registry epoch.

In the same transaction the contract spends the allowance with
`transfer_from`, records the payment ID and emits `X402PaymentSettled`. A failed
transfer rolls back the allowance and nonce. The seller should wait for
confirmed settlement before delivering the resource and use the same
payment ID for retries. Concurrent purchases from one account must coordinate
permit nonces. Rotation invalidates unsubmitted proofs.

## Compatibility

This payload replaces the two-signature format. Upgrade the buyer,
facilitator, settlement contract and native currency together on a network
with account verification enabled. A signature check alone cannot establish
that funds moved or that a permit nonce is still available.
