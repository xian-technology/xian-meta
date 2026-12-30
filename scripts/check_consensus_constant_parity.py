#!/usr/bin/env python3
"""Reject drift between consensus constants that several repos and languages repeat.

Each group lists every place that spells the same rule. A value that changes in
one place must change in all of them in the same release; a definition that
moves must be pointed at here, so the check fails instead of going blind.
"""

import argparse
import ast
import operator
import re
from pathlib import Path

ABCI = "xian-abci"
FEE_POLICY = f"{ABCI}/src/xian/fee_policy.py"
EXECUTION_POLICY = f"{ABCI}/src/xian/execution_policy.py"
NATIVE_POLICY = f"{ABCI}/native-app/src/admission/policy.rs"
VALIDATORS_CONTRACT = "xian-configs/contracts/validators.s.py"
VM_CORE = "xian-contracting/packages/xian-vm-core/src"
CHI_COSTS = "xian-docs-web/reference/chi-costs.md"
CHI_CONCEPT = "xian-docs-web/concepts/chi.md"
UPGRADING = "xian-docs-web/node/upgrading.md"
CRYPTO_RESOURCES = f"{VM_CORE}/crypto_resources.rs"
COMPACT_ACCOUNT = "xian-contracting/packages/xian-fastpath-core/src/compact_account.rs"
HYBRID = "xian-contracting/packages/xian-accounts/src/xian_accounts/hybrid.py"
NATIVE_AUTHORITY = f"{ABCI}/native-app/src/admission/authority.rs"
JS_TRANSACTION = "xian-js/packages/client/src/transaction.ts"
ACCOUNT_PROTOCOL = "xian-meta/docs/ACCOUNT_REGISTRY_PROTOCOL.md"
CRYPTO_DOCS = "xian-docs-web/smart-contracts/stdlib/crypto.md"
MATRICT_PY = f"{ABCI}/src/xian/matrict.py"
MATRICT_POOL_RS = f"{ABCI}/native-app/src/genesis/policy/pool.rs"
CONTRACT_RULES = "xian-ai-skills/xian-contract-skill/references/contract-authoring-rules.md"
PROTOCOLS = f"{VM_CORE}/protocols.rs"
GOVERNANCE = "xian-configs/contracts/governance.s.py"
MAINNET_BUNDLE = "xian-configs/contracts/contracts_mainnet.json"
LOCAL_BUNDLE = "xian-configs/contracts/contracts_local.json"
MAINNET_MANIFEST = "xian-configs/networks/mainnet/manifest.json"
LOCAL_MANIFEST = "xian-configs/networks/local/manifest.json"
STACK_ALERTS = "xian-stack/monitoring/prometheus/rules/shared-network.yml"
NODE_CONFIG = f"{ABCI}/malachite-node/src/config.rs"
NODE_BACKEND = f"{ABCI}/malachite-node/src/backend.rs"
NETWORK_PARAMETERS = "xian-docs-web/reference/network-parameters.md"
TX_LIFECYCLE = "xian-docs-web/concepts/transaction-lifecycle.md"
NUMERIC = "xian-contracting/packages/xian-numeric/src/lib.rs"
JS_NUMBERS = "xian-js/packages/types/src/contract-arguments/numbers.ts"
VALID_CODE = "xian-docs-web/smart-contracts/valid-code.md"
PY_CHI = "xian-py/src/xian_py/chi.py"
JS_CHI = "xian-js/packages/client/src/chi.ts"
# Settings a genesis bundle writes and the docs repeat, by their label in the docs.
NETWORK_SETTINGS = {
    "genesis_registration_fee": "Registration bond",
    **{
        field: f"`{field}`"
        for field in (
            "max_validators",
            "rebalance_interval",
            "activation_delay_epochs",
            "unbonding_period_days",
            "min_self_bond",
            "min_total_bond",
            "max_commission_bps",
            "max_active_set_churn",
            "min_bond_margin_bps",
            "max_new_power_bps",
            "duplicate_vote_slash_bps",
        )
    },
    "proposal_expiry_days": "Proposal expiry",
    "min_patch_delay_blocks": "State patch delay",
    "emergency_patch_delay_blocks": "Emergency patch delay",
    "min_upgrade_delay_blocks": "Protocol upgrade delay",
    "emergency_upgrade_delay_blocks": "Emergency upgrade delay",
    "price": "Price of a name per period",
    "price_forever": "Price of a name forever",
}
# The local bundle leaves these to the defaults of the contract.
GOVERNANCE_DEFAULTS = {"proposal_expiry_days", "min_patch_delay_blocks", "emergency_patch_delay_blocks"}


def policy_row(field: str) -> tuple[str, str]:
    return (UPGRADING, rf"^\| `{field}` \| `([^`]+)` \|$")


def network_settings() -> dict[str, tuple[tuple[str, str], ...]]:
    """Each setting of both genesis bundles against its column in the docs table."""
    return {
        f"{network} {field}": (
            (GOVERNANCE, rf"^\s+{field}: int = (.+),$")
            if network == "local" and field in GOVERNANCE_DEFAULTS
            else (bundle, rf'^\s+"{field}": (\d+),?$'),
            (NETWORK_PARAMETERS, rf"^\| {label} \| {skipped}([\d,]+)[^|]* \|"),
        )
        for field, label in NETWORK_SETTINGS.items()
        for network, bundle, skipped in (
            ("mainnet", MAINNET_BUNDLE, ""),
            ("local", LOCAL_BUNDLE, r"[^|]+ \| "),
        )
    }


GROUPS: dict[str, tuple[tuple[str, str], ...]] = {
    "total validator voting power cap": (
        (VALIDATORS_CONTRACT, r"^MAX_TOTAL_VOTING_POWER = (.+)$"),
        (f"{ABCI}/src/xian/validator_keys.py", r"^MAX_TOTAL_VOTING_POWER = (.+)$"),
        (f"{ABCI}/malachite-node/src/consensus.rs", r"^const MAX_TOTAL_VOTING_POWER: u64 = (.+);$"),
        (f"{ABCI}/native-app/src/system/validators.rs", r"^const MAX_POWER: i64 = (.+);$"),
    ),
    "validator member limit": (
        (VALIDATORS_CONTRACT, r"^MAX_VALIDATOR_ACCOUNTS = (.+)$"),
        (f"{ABCI}/src/xian/validator_keys.py", r"^MAX_MEMBERS = (\d+)"),
    ),
    "governed max_block_chi ceiling": (
        (FEE_POLICY, r"^MAX_BLOCK_CHI_LIMIT = (.+)$"),
        (NATIVE_POLICY, r"\(fees\.max_tx_chi\.\.=(.+?)\)\.contains"),
    ),
    "default max_tx_chi": (
        (FEE_POLICY, r"^DEFAULT_MAX_TX_CHI = (.+)$"),
        (CHI_COSTS, r"^\| chain per-transaction chi cap \(`max_tx_chi`, default\) \| (.+) \|$"),
        (CHI_CONCEPT, r"^\| `max_tx_chi` \| .+ \| (.+) \|$"),
    ),
    "default max_block_chi": (
        (FEE_POLICY, r"^DEFAULT_MAX_BLOCK_CHI = (.+)$"),
        (CHI_COSTS, r"^\| chain per-block chi cap \(`max_block_chi`, default\) \| (.+) \|$"),
        (CHI_CONCEPT, r"^\| `max_block_chi` \| .+ \| (.+) \|$"),
    ),
    "genesis min_tx_chi": (
        (FEE_POLICY, r"^    min_tx_chi: int = (.+)$"),
        (CHI_COSTS, r"^\| transaction minimum \(genesis\) \| (.+) chi \|$"),
    ),
    "genesis bytes_per_chi": (
        (FEE_POLICY, r"^    bytes_per_chi: int = (.+)$"),
        (CHI_COSTS, r"^\| signed wire size minimum \(genesis\) \| 1 chi per started (.+) bytes \|$"),
    ),
    "initial chi per XIAN": (
        ("xian-configs/contracts/chi_cost.s.py", r"^def seed\(initial_rate: int = (.+)\):$"),
        (CHI_COSTS, r"^\| initial paid-mode conversion in canonical bundles \| (.+) chi per XIAN"),
    ),
    "validators' tenths of a fee": (
        ("xian-configs/contracts/rewards.s.py", r"^def seed\(initial_split: list = \[0\.(\d), 0, 0, "),
        (MAINNET_BUNDLE, r'^\s+"initial_split": \[\s+\{\s+"__fixed__": "0\.(\d)"'),
        (LOCAL_BUNDLE, r'^\s+"initial_split": \[\s+\{\s+"__fixed__": "0\.(\d)"'),
        (NETWORK_PARAMETERS, r"^\| Fee split: validators, burn, foundation, developers \| (\d)0%, 0%, 0%, "),
        ("xian-docs-web/concepts/xian-token.md", r"^  Work -->\|(\d)0%\| Validators"),
        ("xian-docs-web/node/staking.md", r"^\| validators \| (\d)0% \|$"),
        ("xian-technology-web/src/sections/Reasons.astro", r"<b>(\d)0%</b> validators"),
    ),
    "VM per-transaction chi ceiling": (
        (f"{VM_CORE}/metering.rs", r"^pub const XIAN_VM_MAX_TRANSACTION_CHI: u64 = (.+);$"),
        (CHI_COSTS, r"never runs one V2 transaction past ([\d,]+) chi"),
    ),
    "nonce jump bound": (
        (f"{VM_CORE}/live_admission.rs", r"^const MAX_NONCE_JUMP: u64 = (.+);$"),
        ("xian-docs-web/reference/glossary.md", r"must increase by 1 through ([\d,]+) in block order"),
        (NETWORK_PARAMETERS, r"^\| Largest nonce step \| (.+) \|$"),
    ),
    "execution revision": (
        (f"{VM_CORE}/lib.rs", r'^pub const XIAN_VM_EXECUTION_REVISION: &str = "([^"]+)";$'),
        policy_row("execution_revision"),
        (CHI_COSTS, r"^`(xvm-execution-\d+)` and gas schedule"),
        ("xian-docs-web/tools/vm.md", r'info\.execution_revision !== "([^"]+)"'),
        ("xian-ai-guides/README.md", r"execution revision `([^`]+)`"),
        ("xian-ai-guides/contracting-guide.md", r"execution revision `([^`]+)`"),
        (CONTRACT_RULES, r"limits target `(xvm-execution-\d+)`"),
        ("xian-meta/docs/COMPILER_RUNTIME_LAUNCH_STATUS.md", r"execution revision is `([^`]+)`"),
    ),
    # Not consensus: the node <-> VM interface the node requires at startup.
    "VM host API revision": (
        (EXECUTION_POLICY, r'^VM_HOST_API_REVISION = "([^"]+)"$'),
        (f"{VM_CORE}/lib.rs", r'^pub const XIAN_VM_HOST_API_REVISION: &str = "([^"]+)";$'),
    ),
    # Not consensus: the index layout that tools and docs compare exactly.
    "BDS schema version": (
        (f"{ABCI}/src/xian/services/bds/sql.py", r"^SCHEMA_VERSION = (.+)$"),
        ("xian-stack/scripts/rehearse-graphql.py", r'key=\'schema_version\'"\) == "(\d+)"'),
        ("xian-stack/docker/postgraphile/readiness.mjs", r"^    index\.schema_version === (\d+) &&$"),
        ("xian-stack/docker/README.md", r"verified index at schema (\d+) and"),
        ("xian-docs-web/node/managing.md", r"Verify schema (\d+),"),
        ("xian-ai-guides/README.md", r"match BDS\s+schema (\d+)\."),
    ),
    "gas schedule": (
        (f"{VM_CORE}/lib.rs", r'^pub const XIAN_VM_SUPPORTED_GAS_SCHEDULES: &\[&str\] = &\["([^"]+)"\];$'),
        policy_row("gas_schedule"),
    ),
    "bytecode version": (
        (f"{VM_CORE}/lib.rs", r'^pub const XIAN_VM_SUPPORTED_BYTECODE_VERSIONS: &\[&str\] = &\["([^"]+)"\];$'),
        policy_row("bytecode_version"),
    ),
    "set codec": (
        (f"{VM_CORE}/lib.rs", r'^pub const XIAN_VM_SET_CODEC: &str = "([^"]+)";$'),
        policy_row("set_codec"),
    ),
    "compiler admission revision": (
        (
            "xian-contracting/packages/xian-compiler-core/src/constants.rs",
            r'^pub const XIAN_VM_V2_ADMISSION_REVISION: &str = "([^"]+)";$',
        ),
        policy_row("compiler_admission_revision"),
        ("xian-docs-web/tools/vm.md", r'info\.compiler_admission_revision !== "([^"]+)"'),
        ("xian-ai-guides/contracting-guide.md", r"contract admission `([^`]+)`"),
        (CONTRACT_RULES, r"^`(xian-admission-\d+)`\. Verify them"),
        ("xian-meta/docs/COMPILER_RUNTIME_LAUNCH_STATUS.md", r"compiler admission revision `([^`]+)`"),
    ),
    "transaction admission revision": (
        (
            "xian-contracting/packages/xian-fastpath-core/src/lib.rs",
            r'^pub const ADMISSION_REVISION: &str = "([^"]+)";$',
        ),
        policy_row("tx_admission_revision"),
    ),
    "account authorization revision": (
        (PROTOCOLS, r'^const ACCOUNT_AUTHORIZATION_REVISION: &str = "([^"]+)";$'),
        policy_row("account_authorization_revision"),
        (ACCOUNT_PROTOCOL, r"^Under `(xian-account-authorization-\d+)`, "),
    ),
    "state root format": (
        (f"{VM_CORE}/state_root.rs", r'^pub const STATE_ROOT_FORMAT: &str = "([^"]+)";$'),
        policy_row("state_root"),
    ),
    # The protocol schedule (`__execution_policy`): vm-core's table and limits,
    # the genesis builders, the governance seed, the network files, the node
    # wrappers and alerts, and the operator docs.
    "protocol stop exit code": (
        (PROTOCOLS, r"^pub const PROTOCOL_STOP_EXIT_CODE: i32 = (.+);$"),
        (f"{ABCI}/malachite-node/src/protocol.rs", r"^pub const PROTOCOL_STOP_EXIT_CODE: i32 = (.+);$"),
        ("xian-stack/docker/malachite/run-node.sh", r"^\s+if \(\( status == (\d+) \)\); then$"),
        ("xian-stack/scripts/localnet_protocol_upgrade.py", r"^PROTOCOL_STOP_EXIT_CODE = (.+)$"),
        (STACK_ALERTS, r'\(exit code (\d+), log line "protocol stop:"\)'),
        (UPGRADING, r"exits with status `(\d+)`"),
    ),
    "unsupported upgrade warning interval": (
        (f"{ABCI}/native-app/src/protocol.rs", r"^const WARNING_INTERVAL: u64 = (.+);$"),
        (EXECUTION_POLICY, r"^UPGRADE_WARNING_INTERVAL = (.+)$"),
        (UPGRADING, r"It logs an error every ([\d,]+) blocks\."),
    ),
    "release protocols": (
        (PROTOCOLS, r"^pub static PROTOCOLS: &\[&Protocol\] = &\[&P(\d+)\];$"),
        ("xian-stack/scripts/release_protocols.py", r"^RELEASE_PROTOCOLS = \[(\d+)\]$"),
        (UPGRADING, r"^Current releases implement protocol `(\d+)` only\.$"),
    ),
    "public upgrade lead floor": (
        (PROTOCOLS, r"^pub const PUBLIC_MIN_LEAD_BLOCKS: u64 = (.+);$"),
        (EXECUTION_POLICY, r"^PUBLIC_SCHEDULE_LIMITS = ScheduleLimits\(min_lead_blocks=([\d_]+),"),
        (GOVERNANCE, r"^\s+upgrade_lead_floor_blocks: int = (.+),$"),
        (MAINNET_BUNDLE, r'^\s+"min_lead_blocks": (\d+),$'),
        (MAINNET_MANIFEST, r'^\s+"min_lead_blocks": (\d+),$'),
        (STACK_ALERTS, r"on \(job, instance\) xian_validator_head_height < (\d+)\)"),
        (UPGRADING, r"^\| `min_lead_blocks` \| ([\d,]+) \| [\d,]+ \|$"),
    ),
    "public upgrade cancel cutoff": (
        (PROTOCOLS, r"^pub const PUBLIC_CANCEL_CUTOFF_BLOCKS: u64 = (.+);$"),
        (EXECUTION_POLICY, r"^PUBLIC_SCHEDULE_LIMITS = .+, cancel_cutoff_blocks=([\d_]+)\)$"),
        (MAINNET_BUNDLE, r'^\s+"cancel_cutoff_blocks": (\d+)$'),
        (MAINNET_MANIFEST, r'^\s+"cancel_cutoff_blocks": (\d+)$'),
        (UPGRADING, r"^\| `cancel_cutoff_blocks` \| ([\d,]+) \| [\d,]+ \|$"),
    ),
    "local upgrade lead floor": (
        (LOCAL_BUNDLE, r'^\s+"min_lead_blocks": (\d+),$'),
        (LOCAL_MANIFEST, r'^\s+"min_lead_blocks": (\d+),$'),
        (UPGRADING, r"^\| `min_lead_blocks` \| [\d,]+ \| ([\d,]+) \|$"),
    ),
    "local upgrade cancel cutoff": (
        (LOCAL_BUNDLE, r'^\s+"cancel_cutoff_blocks": (\d+)$'),
        (LOCAL_MANIFEST, r'^\s+"cancel_cutoff_blocks": (\d+)$'),
        (UPGRADING, r"^\| `cancel_cutoff_blocks` \| [\d,]+ \| ([\d,]+) \|$"),
    ),
    # The node-owned account registry the VM's crypto.verify_account reads.
    "account policy key": (
        (f"{VM_CORE}/account_policy.rs", r"^pub const POLICY_KEY: &str = (.+);$"),
        (f"{ABCI}/src/xian/account_registry.py", r"^POLICY_KEY = (.+)$"),
    ),
    "account record key prefix": (
        (f"{VM_CORE}/account_policy.rs", r'^    format!\("(_accounts\.records:)\{owner\}"\)$'),
        (f"{ABCI}/src/xian/account_registry.py", r'^RECORD_PREFIX = "([^"]+)"$'),
        (f"{ABCI}/native-app/src/genesis/policy.rs", r'strip_prefix\("(_accounts\.records:)"\)'),
    ),
    "listed old account key prefix": (
        (f"{ABCI}/src/xian/account_registry.py", r"^LEGACY_PREFIX = (.+)$"),
        (NATIVE_AUTHORITY, r"^pub(?:\(crate\))? const LEGACY_PREFIX: &str = (.+);$"),
    ),
    # Hybrid account wire (ACCOUNT_REGISTRY_PROTOCOL.md): signers, both admissions and the VM.
    "account authorization frame tag": (
        (COMPACT_ACCOUNT, r"^pub const FRAME_TAG: &\[u8\] = (.+);$"),
        (HYBRID, r"^FRAME_TAG = (.+)$"),
        (JS_TRANSACTION, r"^const AUTH_TAG = utf8ToBytes\((.+)\);$"),
    ),
    "account opening tag": (
        (COMPACT_ACCOUNT, r"^pub const OPENING_TAG: &\[u8\] = (.+);$"),
        (HYBRID, r"^OPENING_TAG = (.+)$"),
        (JS_TRANSACTION, r"^const OPENING_TAG = utf8ToBytes\((.+)\);$"),
    ),
    "account authorization frame bytes": (
        (COMPACT_ACCOUNT, r"^pub const FRAME_BYTES: usize = (.+);$"),
        (NATIVE_AUTHORITY, r"^type Frame = \[u8; (\d+)\];$"),
        (JS_TRANSACTION, r"^export const COMPACT_AUTH_BYTES = (.+);$"),
        (ACCOUNT_PROTOCOL, r"^  58 49 41 4e 01 \|\| hybrid_frame\[(\d+)\] \|\| payload$"),
    ),
    "native pay record tag": (
        (COMPACT_ACCOUNT, r"^pub const PAY_MAGIC: &\[u8\] = (.+);$"),
        (HYBRID, r"^PAY_MAGIC = (.+)$"),
        (JS_TRANSACTION, r"^const PAY_MAGIC = utf8ToBytes\((.+)\);$"),
    ),
    "native pay record bytes": (
        (COMPACT_ACCOUNT, r"^pub const PAY_BYTES: usize = (.+);$"),
        (HYBRID, r"^PAY_BYTES = (.+)$"),
        ("xian-js/packages/client/src/matrict/bytes.ts", r"^export const PAY_BYTES = (.+);$"),
        (ACCOUNT_PROTOCOL, r"XMP1_pay_record\[(\d+)\]"),
        ("xian-contracting/packages/xian-matrict/PROTOCOL.md", r"carries the ([\d,]+)-byte binary record"),
    ),
    "contract proof signing role": (
        (f"{VM_CORE}/signature_components.rs", r'^\s+Self::ContractProof => (b"[a-z_]+"),$'),
        ("xian-py/src/xian_py/hybrid.py", r'^\s+return self\._sign_payload\(payload, ("[a-z_]+")\)\.hex\(\)$'),
        ("xian-py/src/xian_py/x402.py", r'^\s+role=("[a-z_]+"),$'),
        ("xian-js/packages/client/src/hybrid.ts", r'contractProofPayload\(contract, b\.sender, message\), ("[a-z_]+"),$'),
    ),
    "wallet approval signing role": (
        (f"{VM_CORE}/signature_components.rs", r'^\s+Self::WalletApproval => (b"[a-z_]+"),$'),
        ("xian-py/src/xian_py/hybrid.py", r'wallet_approval_payload\(proposal_id\), ("[a-z_]+")\)\.hex\(\)$'),
        ("xian-js/packages/client/src/hybrid.ts", r'walletApprovalPayload\(proposalId\), ("[a-z_]+")\);$'),
    ),
    "contract account proof message limit": (
        (CRYPTO_RESOURCES, r'limit\(msg\.len\(\), (.+), "account message"\)'),
        (CRYPTO_DOCS, r"UTF-8 message up to ([\d,]+) bytes"),
        (ACCOUNT_PROTOCOL, r"UTF-8 message \(at most ([\d,]+) bytes\)"),
    ),
    "crypto.verify_account fixed cost": (
        (CRYPTO_RESOURCES, r"charge_execution_cost\((VERIFY_FIXED_WORK \+ [\d_]+) \+ \d+ \* msg\.len"),
        (CHI_COSTS, r"^\| `crypto\.verify_account` \| ([\d,]+) \|"),
    ),
    "crypto.verify_account byte cost": (
        (CRYPTO_RESOURCES, r"charge_execution_cost\(VERIFY_FIXED_WORK \+ [\d_]+ \+ (\d+) \* msg\.len"),
        (CHI_COSTS, r"^\| `crypto\.verify_account` \| [\d,]+ \| (\d+) per message UTF-8 byte \|$"),
    ),
    "crypto.verify fixed cost": (
        (CRYPTO_RESOURCES, r"^const VERIFY_FIXED_WORK: u64 = (.+);$"),
        (CHI_COSTS, r"^\| `crypto\.verify` \| ([\d,]+) \|"),
    ),
    "crypto.verify_ml_dsa_65 fixed cost": (
        (CRYPTO_RESOURCES, r"^\s+([\d_]+) \+ 4 \* message\.len\(\) as u64 \+ 2 \* \(key\.len"),
        (CHI_COSTS, r"^\| `crypto\.verify_ml_dsa_65` \| ([\d,]+) \|"),
    ),
    # MatRiCT pool genesis pins: the Python and Rust applications and the clients.
    "MatRiCT pool suite": (
        (MATRICT_PY, r'^SUITE = "([^"]+)"$'),
        (f"{ABCI}/native-app/src/matrict.rs", r'^pub\(crate\) const SUITE: &str = "([^"]+)";$'),
        ("xian-js/packages/client/src/matrict/rpc.ts", r'p\.suite === "([^"]+)"'),
        ("xian-wallet-cli/src/xian_wallet_cli/matrict_history.py", r'^SUITE = "([^"]+)"$'),
    ),
    "MatRiCT pool source hash": (
        (MATRICT_PY, r"^SOURCE_HASH = (.+)$"),
        (MATRICT_POOL_RS, r"^const SOURCE_HASH: &str = (.+);$"),
    ),
    "MatRiCT currency source hash": (
        (MATRICT_PY, r"^CURRENCY_HASH = (.+)$"),
        (MATRICT_POOL_RS, r"^const CURRENCY_HASH: &str = (.+);$"),
    ),
    # Node query limits the Python and Rust applications both serve.
    "simulation payload limit": (
        (f"{ABCI}/src/xian/simulator.py", r"^MAX_SIMULATION_PAYLOAD_BYTES = (.+)$"),
        (f"{ABCI}/native-app/src/query/simulation/input/decode.rs", r"^const MAX_BYTES: usize = (.+);$"),
        (f"{ABCI}/native-app/README.md", r"The decoded limit is ([\d,]+) bytes"),
    ),
    # Limits of the node that both applications and the docs repeat.
    "transaction bytes": (
        (NODE_CONFIG, r"^pub const MAX_TX_BYTES: usize = (.+);$"),
        (f"{ABCI}/native-app/src/admission/queue.rs", r"^const MAX_TX_BYTES: usize = (.+);$"),
        (f"{ABCI}/src/xian/node_defaults.py", r"^DEFAULT_MAX_TX_BYTES = (.+)$"),
        (NETWORK_PARAMETERS, r"^\| Transaction size, at most \| (.+) \|$"),
    ),
    "block bytes": (
        (NODE_CONFIG, r"^pub const MAX_BLOCK_BYTES: usize = (.+);$"),
        (NETWORK_PARAMETERS, r"^\| Block size, at most \| (.+) \|$"),
    ),
    "block transactions": (
        (f"{ABCI}/malachite-node/src/consensus.rs", r"^pub const MAX_BLOCK_TXS: usize = (.+);$"),
        (NETWORK_PARAMETERS, r"^\| Transactions per block, at most \| (.+) \|$"),
    ),
    "pending transaction seconds": (
        (NODE_BACKEND, r"^const MAX_PENDING_AGE: Duration = Duration::from_secs\((.+)\);$"),
        (NETWORK_PARAMETERS, r"^\| Time a pending transaction waits, at most \| (\d+) seconds \|$"),
    ),
    "pending bytes of one sender": (
        (NODE_BACKEND, r"^const SENDER_PENDING_BYTES: usize = (.+);$"),
        (TX_LIFECYCLE, r"^(\d+ KiB) there\."),
    ),
    "contract source bytes": (
        ("xian-contracting/packages/xian-compiler-core/src/limits.rs", r"^pub const MAX_SOURCE_BYTES: usize = (.+);$"),
        ("xian-hub-web/contracting_hub/integrations/playground.py", r"^MAX_SOURCE_BYTES = (.+)$"),
        ("xian-playground-web/src/lib/workspace/model.ts", r"^export const MAX_SOURCE_BYTES = (.+);$"),
        (NETWORK_PARAMETERS, r"^\| Contract source, at most \| (.+) \|$"),
        (VALID_CODE, r"submitted contract source may not exceed `(.+)` bytes"),
    ),
    "decimal places": (
        (NUMERIC, r"^pub const DECIMAL_SCALE: usize = (.+);$"),
        (f"{VM_CORE}/values.rs", r"^const DECIMAL_SCALE: u32 = (.+);$"),
        (JS_NUMBERS, r"^export const DECIMAL_SCALE = (.+);$"),
        (VALID_CODE, r"up to \d+ whole and (\d+) fractional digits"),
    ),
    "decimal whole digits": (
        (NUMERIC, r"^pub const DECIMAL_INTEGER_DIGITS: usize = (.+);$"),
        (JS_NUMBERS, r"^export const DECIMAL_INTEGER_DIGITS = (.+);$"),
        (VALID_CODE, r"up to (\d+) whole and \d+ fractional digits"),
    ),
    "integer bits": (
        (NUMERIC, r"^pub const INTEGER_BITS: u64 = (.+);$"),
        ("xian-contracting/packages/xian-runtime-types/src/xian_runtime_types/numeric_wire.py", r"^MAX_INTEGER_BITS = (.+)$"),
        (JS_NUMBERS, r"^export const INTEGER_BITS = (.+)n;$"),
        (VALID_CODE, r"integer values have at most (\d+) magnitude bits"),
    ),
    # Chi the clients add to an estimate. Too little and a transaction fails.
    "SDK chi limit": (
        (FEE_POLICY, r"^DEFAULT_MAX_TX_CHI = (.+)$"),
        (PY_CHI, r"^MAX_TX_CHI = (.+)$"),
        (JS_CHI, r"^export const MAX_TX_CHI = (.+);$"),
    ),
    "SDK chi margin": (
        (PY_CHI, r"^CHI_ESTIMATE_MARGIN = (.+)$"),
        (JS_CHI, r"^export const CHI_ESTIMATE_MARGIN = (.+);$"),
    ),
    "SDK chi margin of a withdrawal": (
        (PY_CHI, r"^WITHDRAWAL_CHI_MARGIN = (.+)$"),
        (JS_CHI, r"^export const WITHDRAWAL_CHI_MARGIN = (.+);$"),
        (CHI_CONCEPT, r"^\(`undelegate` or `unbond_self`\) gets (\d+) chi"),
    ),
    "SDK chi margin of a claimed withdrawal": (
        (PY_CHI, r"^CLAIM_UNBOND_CHI_MARGIN = (.+)$"),
        (JS_CHI, r"^export const CLAIM_UNBOND_CHI_MARGIN = (.+);$"),
        (CHI_CONCEPT, r"claiming it \(`claim_unbond`\) (\d+),$"),
    ),
    "chi margin of a DAO call": (
        (PY_CHI, r"^DAO_CHI_MARGIN = (.+)$"),
        (JS_CHI, r"^export const DAO_CHI_MARGIN = (.+);$"),
        ("xian-dao/web/src/lib/send.ts", r"^export const CHI_MARGIN = (.+);$"),
        (CHI_CONCEPT, r"^get (\d+), because a vote can turn the result"),
    ),
    "chi margin of a validator vote": (
        (PY_CHI, r"^VALIDATOR_VOTE_CHI_MARGIN = (.+)$"),
        (JS_CHI, r"^export const VALIDATOR_VOTE_CHI_MARGIN = (.+);$"),
        (CHI_CONCEPT, r"^`vote` of `validators` and `governance` gets (\d+)"),
    ),
    "chi margin of a cancelled payout": (
        (PY_CHI, r"^CANCEL_PAYOUT_CHI_MARGIN = (.+)$"),
        (JS_CHI, r"^export const CANCEL_PAYOUT_CHI_MARGIN = (.+);$"),
        (CHI_CONCEPT, r"^`cancel_payout` of `dao` gets (\d+)"),
    ),
    "chi margin of a swap": (
        ("xian-dex/web/src/lib/constants.ts", r"^export const SWAP_CHI_MARGIN = (.+);$"),
        ("xian-dex-automation/src/xian_dex_automation/dex.py", r"^SWAP_CHI_MARGIN = (.+)$"),
        ("xian-docs-web/tools/xian-dex-automation.md", r"adds the fixed (\d+)-chi swap margin$"),
    ),
    "extra chi without a warning": (
        ("xian-wallet-browser/packages/wallet-core/src/approvals.ts", r"^const ACCEPTED_EXTRA_CHI = (.+);$"),
        ("xian-wallet-mobile/src/lib/unused-chi.ts", r"^const ACCEPTED_EXTRA_CHI = (.+);$"),
        ("xian-wallet-cli/src/xian_wallet_cli/presentation.py", r"^ACCEPTED_EXTRA_CHI = (.+)$"),
    ),
    # The sites load this package in the browser, and the docs tell readers to install it.
    "WebAssembly compiler version": (
        ("xian-js/package.json", r'^    "@xian-tech/compiler": "(.+)",$'),
        ("xian-ide-web/package.json", r'^    "@xian-tech/compiler": "(.+)",$'),
        ("xian-playground-web/package.json", r'^    "@xian-tech/compiler": "(.+)",$'),
        ("xian-docs-web/tools/xian-js.md", r"^npm install --save-exact @xian-tech/compiler@(.+)$"),
    ),
    "permit message tag": (
        ("xian-configs/contracts/currency.s.py", r'^    message = "([^":]+):" \+ '),
        ("xian-configs/contracts/token_factory.s.py", r"^    \" message = '([^':]+):' \+ "),
        ("xian-xips/XSC002_account_permits/XSC002.py", r'^    message = "([^":]+):" \+ '),
        ("xian-py/src/xian_py/permits.py", r'^XIAN_PERMIT_MESSAGE_TAG = "(.+)"$'),
        ("xian-js/packages/client/src/permits.ts", r'^export const XIAN_PERMIT_MESSAGE_TAG = "(.+)";$'),
        ("xian-docs-web/smart-contracts/standards/xsc-0002.md", r"^The signed message starts with `([^`:]+):`"),
    ),
    **network_settings(),
}

# Revision identifiers such as xvm-execution-21, storage keys such as
# _accounts.records: and package versions are compared as text.
REVISION = re.compile(r"\d+\.\d+\.\d+|[a-z][a-z0-9_]*(?:-[a-z0-9]+)+|_?[a-z][a-z0-9_]*\.[a-z0-9_]+:?")
# Rust spellings of the same integers; Rust `/` on integers truncates.
RUST_TERMS = ((re.compile(r"i64::MAX(?: as u64)?"), f"({2**63 - 1})"),)
# Sizes as the docs write them.
SIZE_TERMS = ((re.compile(r"(\d+) KiB"), r"\1 * 1024"), (re.compile(r"(\d+) MiB"), r"\1 * 1024 * 1024"))
OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.FloorDiv: operator.floordiv,
    ast.Pow: operator.pow,
}
MAX_EXPONENT = 512
Value = int | bytes | str


# A name in a site's expression refers to its one Rust, Python or JS constant definition in that file.
DEFINITIONS = (
    r"^\s*(?:pub(?:\([a-z]+\))? )?const {name}: [^=]+ = (.+);$",
    r"^{name} = (.+)$",
    r"^(?:export )?const {name} = (.+);$",
)
MAX_NAME_DEPTH = 4


def _no_names(name: str) -> Value:
    raise ValueError(f"unknown name {name}")


def _operate(node: ast.BinOp, left: Value, right: Value) -> Value:
    if isinstance(node.op, ast.Pow) and type(right) is int and right > MAX_EXPONENT:
        raise ValueError("exponent too large")
    try:
        return OPERATORS[type(node.op)](left, right)
    except TypeError as error:
        raise ValueError(f"unsupported operands in {ast.dump(node)}") from error


def _evaluate(node: ast.AST, names) -> Value:
    if isinstance(node, ast.Constant) and type(node.value) in (int, bytes, str):
        # Byte and text literals compare by their bytes: Rust b"..", Python and JS "..".
        return node.value.encode() if type(node.value) is str else node.value
    if isinstance(node, ast.Name):
        return names(node.id)
    if isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
        return _operate(node, _evaluate(node.left, names), _evaluate(node.right, names))
    raise ValueError(f"unsupported expression {ast.dump(node)}")


def value(text: str, names=_no_names) -> Value:
    """The integer or bytes an expression spells in Python, Rust or JS, else a revision's text."""
    text = text.strip()
    if REVISION.fullmatch(text):
        return text
    for pattern, replacement in (*RUST_TERMS, *SIZE_TERMS):
        text = pattern.sub(replacement, text)
    text = re.sub(r"(?<=\d),(?=\d{3})", "", text)
    text = re.sub(r"(?<![/])/(?![/])", "//", text)
    try:
        tree = ast.parse(text, mode="eval")
    except SyntaxError as error:
        raise ValueError(f"unsupported value {text!r}") from error
    return _evaluate(tree.body, names)


def _definitions(text: str, depth: int = 0):
    def resolve(name: str) -> Value:
        if depth >= MAX_NAME_DEPTH:
            raise ValueError(f"names nest deeper than {MAX_NAME_DEPTH} at {name}")
        found = [
            match
            for pattern in DEFINITIONS
            for match in re.findall(pattern.format(name=re.escape(name)), text, re.MULTILINE)
        ]
        if len(found) != 1:
            raise ValueError(f"name {name} has {len(found)} definitions")
        return value(found[0], _definitions(text, depth + 1))

    return resolve


def read_site(workspace: Path, path: str, pattern: str) -> tuple[Value | None, str | None]:
    file = workspace / path
    if not file.is_file():
        return None, f"{path} is missing"
    text = file.read_text(encoding="utf-8")
    matches = re.findall(pattern, text, re.MULTILINE)
    if len(matches) != 1:
        if not matches:
            return None, f"{path} no longer matches {pattern!r}"
        return None, f"{path} matches {len(matches)} times {pattern!r}"
    try:
        return value(matches[0], _definitions(text)), None
    except ValueError as error:
        return None, f"{path}: {error}"


def check(workspace: Path, groups=GROUPS) -> list[str]:
    errors = []
    for name, sites in groups.items():
        found = {}
        for path, pattern in sites:
            site_value, error = read_site(workspace, path, pattern)
            if error:
                errors.append(f"{name}: {error}")
            else:
                found[path] = site_value
        if len(set(map(repr, found.values()))) > 1:
            values = ", ".join(f"{path}={site_value}" for path, site_value in found.items())
            errors.append(f"{name} differs: {values}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace-root", type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args()
    errors = check(args.workspace_root)
    for error in errors:
        print(error)
    if not errors:
        print(f"{len(GROUPS)} repeated consensus constants agree across repos")
    return bool(errors)


if __name__ == "__main__":
    raise SystemExit(main())
