# Hybrid account wire protocol

The Xian application authenticates account transactions against committed
state. The registry is stored in `_accounts.records:<sender>`; the chain-wide
selector is `_accounts.policy`. A record has exactly four fields: `version`
(integer 1), `epoch` (uint64), `active` and `recovery`. Both roles contain
exactly `ed25519` (32 bytes) and `ml_dsa_65` (1,952 bytes) in lowercase hex.
The Ed25519 public points must be canonical and prime order. The two roles
must have distinct Ed25519 and ML-DSA keys.

For a new self-certifying account, take SHA3-256 of the concatenation below
and render the digest as 64 lowercase hex digits. All public keys are raw
bytes of fixed length. A legacy enrollment or explicit genesis binding
retains its approved address. Key changes never recompute an address.

```text
ASCII("XIAN_ACCOUNT_ADDRESS_V1") || 00 || active.ed25519 || active.ml_dsa_65
                                       || recovery.ed25519 || recovery.ml_dsa_65
```

## Signatures and encoding

Use big-endian unsigned integers. The payload is the network's canonical UTF-8
JSON representation of its seven transaction payload fields, including the
existing V2 numeric encoding. Lengths below count bytes. In this notation
`00` is one NUL byte and `01` is one byte of value 1. The role is the ASCII
string `transaction`, `authority`, `new_active`, `new_recovery`,
`contract_proof` or `wallet_approval`.

```text
authority for legacy enrollment:
  ASCII("XIAN-ACCOUNT-ENROLL") || 00 01 01 || u32(len(payload)) || payload

hybrid transcript:
  ASCII("XIAN-ACCOUNT-TX") || 00 01 01 || u8(len(role)) || role
  || u64(epoch) || ed25519_pub || ml_dsa_65_pub || u32(len(payload)) || payload

hybrid frame:
  ASCII("XIAN-ACCOUNT-AUTH") || 00 01 01 || u64(epoch)
  || Ed25519(transcript)[64] || ML-DSA-65(transcript, empty_context)[3309]

strict v2 ordinary transaction, except native pay:
  58 49 41 4e 01 || hybrid_frame[3401] || payload

strict v2 con_native_shielded_pool.pay:
  58 49 41 4e 01 || hybrid_frame[3401] || XMP1_pay_record[97241] || header
```

For native pay the record starts with `58 4d 50 31 02`. The header is the
canonical payload with exactly `{"record":""}` as its kwargs. Reconstruct
the signed payload by setting that field to the record's standard padded
Base64 string before checking either signature. The full reconstructed
payload must fit 131,072 bytes. Reject other operations with a binary
prefix and reject the text-only form for native pay. Deposits and
withdrawals use the ordinary frame. Meter and hash the submitted bytes.

Both signatures cover the complete transcript, with no application prehash.
The node requires the suite and epoch of the committed role. A v1 registered
spend uses canonical outer `xian_account_v1` JSON in the historical ASCII-hex
wire form, with `auth.scheme = ed25519_ml_dsa_65_v1` and a hex `signature`.
The compact binary form is the sole encoding for a v2 ordinary spend.
Xian hashes the exact wire bytes for the transaction ID. A wallet selects
the format from trusted chain policy before submission.

## Account operations

Transitions use the existing canonical ASCII-hex envelope with `_accounts` as
the contract and `kwargs = {"record": <proposed public record>}`. A
`new_active` and a `new_recovery` proof bind the proposed keys to the same
chain, operation, fee limit, nonce and sender.

| Operation | Current authority and additional conditions |
| --- | --- |
| `create` | No prior record, epoch zero, matching derived sender. The two new roles sign the payload. The `signature` field carries the `new_active` proof, and `recovery_proof` carries the other. |
| `enroll` | No prior record, enrollment open, legacy Ed25519 signature over the enrollment transcript, epoch zero and both possession proofs. Under v2 also an address that genesis lists. |
| `rotate` | The current recovery pair signs the rotation payload as `authority`. Both replacement roles prove possession at the next epoch. |
| `recover` | The current recovery pair signs the recovery payload as `authority`. Both replacement roles prove possession at the next epoch. |

Both operations replace the recovery keys, so both require the current
recovery holder's approval. The operation name is part of the signed payload.
Keep the encrypted master offline and provision only the active credential on
the spending device. Losing every copy of the current recovery credential and
master leaves the holder able to spend with the active key but unable to replace
the account's key record.

The contract call payload, operation, key epoch and role provide distinct
signature domains. For rotation or recovery, each replacement key must differ
from the keys in both old roles. Registering consumes the account nonce and
pays the configured transition chi. Key transitions take effect for later
blocks. A second action from the transitioning sender in the same proposal is
rejected. Proposal checks and replay reproduce the same authorization, nonce,
fee, record and application root. Queries and caches confer no authority.

Under `xian-account-authorization-3`, spends and account transitions share
one nonce sequence. The first nonce is between 0 and 1,023 inclusive.
Each subsequent nonce advances by 1 to 1,024 from that sender's previous
nonce in block order. Mempool admission uses only committed state.

See [Malachite cryptography](MALACHITE_CRYPTOGRAPHY.md) for validator and peer identity.

## Contract account proofs

`crypto.verify_account(owner, msg, signature)` reads the node-owned policy
(v1 or v2) and registered active keys for a canonical account handle. It
verifies the existing hybrid frame with the current epoch, the signing role
`contract_proof` and a binary payload consisting of one byte with the length
of the verifying contract's name (`ctx.this`, the contract calling
`crypto.verify_account`), that name, the 32 decoded owner bytes and the UTF-8 message (at most 65,536 bytes). The dedicated role separates it from
transactions, transitions and wallet approvals; the name makes a proof for one
contract fail in every other.
Both signatures must verify. The contract binds chain, application, purpose,
expiry and replay state. Callers must never accept a record from the signer
as authority. Key rotation invalidates outstanding proofs at the new epoch.

`currency.permit` consumes one owner nonce and binds the chain, token, owner,
spender, amount, deadline and optional application context. Only the named
spender may redeem a contextual permit through the token. For x402 the
context commits to the complete payment message, so a single active account
proof authorizes the exact purchase.

## Wallet approvals

An off-chain wallet proposal approval (`xian-wallet-cli approve`) is signed by
the active pair with the role `wallet_approval` over the 32 bytes of the
proposal digest. No node or VM path verifies this role: the wallet that submits
the proposal verifies the approval against the committed record and epoch
before it broadcasts the separately signed transaction. The role is the only
domain; an approval never verifies as a transaction and a transaction
signature never verifies as an approval. Approvals signed before this role
existed (role `transaction` over `XIAN-WALLET-APPROVAL\0v1` and the digest) are
refused.
