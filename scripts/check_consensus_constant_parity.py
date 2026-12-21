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


def policy_row(field: str) -> tuple[str, str]:
    return (UPGRADING, rf"^\| `{field}` \| `([^`]+)` \|$")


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
    "governed bytes_per_chi ceiling": (
        (FEE_POLICY, r"self\.bytes_per_chi > (.+?):$"),
        (NATIVE_POLICY, r"\(1\.\.=(.+?)\)\.contains\(&minimums\.bytes_per_chi\)"),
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
    "VM per-transaction chi ceiling": (
        (f"{VM_CORE}/metering.rs", r"^pub const XIAN_VM_MAX_TRANSACTION_CHI: u64 = (.+);$"),
        (CHI_COSTS, r"never runs one V2 transaction past ([\d,]+) chi"),
    ),
    "nonce jump bound": (
        (f"{VM_CORE}/live_admission.rs", r"^const MAX_NONCE_JUMP: u64 = (.+);$"),
        ("xian-docs-web/reference/glossary.md", r"must increase by 1 through ([\d,]+) in block order"),
    ),
    "execution revision": (
        (EXECUTION_POLICY, r'^VM_EXECUTION_REVISION = "([^"]+)"$'),
        (f"{VM_CORE}/lib.rs", r'^pub const XIAN_VM_EXECUTION_REVISION: &str = "([^"]+)";$'),
        policy_row("execution_revision"),
    ),
    "gas schedule": (
        (EXECUTION_POLICY, r'^VM_GAS_SCHEDULE = "([^"]+)"$'),
        (f"{VM_CORE}/lib.rs", r'^pub const XIAN_VM_SUPPORTED_GAS_SCHEDULES: &\[&str\] = &\["([^"]+)"\];$'),
        policy_row("gas_schedule"),
    ),
    "bytecode version": (
        (EXECUTION_POLICY, r'^VM_BYTECODE_VERSION = "([^"]+)"$'),
        (f"{VM_CORE}/lib.rs", r'^pub const XIAN_VM_SUPPORTED_BYTECODE_VERSIONS: &\[&str\] = &\["([^"]+)"\];$'),
        policy_row("bytecode_version"),
    ),
    "set codec": (
        (EXECUTION_POLICY, r'^SET_CODEC = "([^"]+)"$'),
        (f"{VM_CORE}/lib.rs", r'^pub const XIAN_VM_SET_CODEC: &str = "([^"]+)";$'),
        policy_row("set_codec"),
    ),
    "compiler admission revision": (
        (EXECUTION_POLICY, r'^COMPILER_ADMISSION_REVISION = "([^"]+)"$'),
        (
            "xian-contracting/packages/xian-compiler-core/src/constants.rs",
            r'^pub const XIAN_VM_V2_ADMISSION_REVISION: &str = "([^"]+)";$',
        ),
        policy_row("compiler_admission_revision"),
    ),
    "transaction admission revision": (
        (EXECUTION_POLICY, r'^TX_ADMISSION_REVISION = "([^"]+)"$'),
        (
            "xian-contracting/packages/xian-fastpath-core/src/lib.rs",
            r'^pub const ADMISSION_REVISION: &str = "([^"]+)";$',
        ),
        policy_row("tx_admission_revision"),
    ),
    "account authorization revision": (
        (EXECUTION_POLICY, r'^ACCOUNT_AUTHORIZATION_REVISION = "([^"]+)"$'),
        (NATIVE_POLICY, r'^\s+"account_authorization_revision": "([^"]+)"$'),
        policy_row("account_authorization_revision"),
    ),
}

# Revision identifiers such as xvm-execution-21 are compared as text.
REVISION = re.compile(r"[a-z][a-z0-9_]*(?:-[a-z0-9]+)+")
# Rust spellings of the same integers; Rust `/` on integers truncates.
RUST_TERMS = ((re.compile(r"i64::MAX(?: as u64)?"), f"({2**63 - 1})"),)
OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.FloorDiv: operator.floordiv,
    ast.Pow: operator.pow,
}
MAX_EXPONENT = 512


def _evaluate(node: ast.AST) -> int:
    if isinstance(node, ast.Constant) and type(node.value) is int:
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
        left, right = _evaluate(node.left), _evaluate(node.right)
        if isinstance(node.op, ast.Pow) and right > MAX_EXPONENT:
            raise ValueError("exponent too large")
        return OPERATORS[type(node.op)](left, right)
    raise ValueError(f"unsupported expression {ast.dump(node)}")


def value(text: str) -> int | str:
    """The integer an expression spells in Python or Rust, else the text itself."""
    text = text.strip()
    if REVISION.fullmatch(text):
        return text
    for pattern, replacement in RUST_TERMS:
        text = pattern.sub(replacement, text)
    text = re.sub(r"(?<=\d),(?=\d{3})", "", text)
    text = re.sub(r"(?<![/])/(?![/])", "//", text)
    try:
        tree = ast.parse(text, mode="eval")
    except SyntaxError as error:
        raise ValueError(f"unsupported value {text!r}") from error
    return _evaluate(tree.body)


def read_site(workspace: Path, path: str, pattern: str) -> tuple[int | str | None, str | None]:
    file = workspace / path
    if not file.is_file():
        return None, f"{path} is missing"
    matches = re.findall(pattern, file.read_text(encoding="utf-8"), re.MULTILINE)
    if len(matches) != 1:
        if not matches:
            return None, f"{path} no longer matches {pattern!r}"
        return None, f"{path} matches {len(matches)} times {pattern!r}"
    try:
        return value(matches[0]), None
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
