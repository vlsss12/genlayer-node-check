# GenLayer Node Check

A small read-only triage CLI for operators on chain 4221. An HTTP 200 alone cannot tell you whether your head is moving. Compare three local head observations with a separate reference before investigating a stall. No Python packages, wallet or signing required.

## Try the synthetic incident

    python3 -m unittest -v
    python3 node_check.py --replay stall.json
    echo $?

The replay intentionally exits 2. Both endpoints report chain 4221 and health returns 200 throughout. The local head stays at 80 while the reference advances from 100 to 106. Expected output:

    {"status": "LOCAL_STALL", "exit": 2, "lag_blocks": [20, 23, 26], "local_progress": 0, "reference_progress": 6, "health_http": [200, 200, 200]}

Each replay row is [local chain ID, reference chain ID, local height, reference height, local health HTTP status]. Use time-ordered readings at comparable intervals.

## Operator mode

Set LOCAL_RPC and REFERENCE_RPC to distinct, credential-free endpoints for the **same** network. Bradbury and Clarke share a chain ID, so verify the network separately. Keep ops local. Use a reference operated independently of your node.

    python3 node_check.py --local "$LOCAL_RPC" --reference "$REFERENCE_RPC" --ops http://127.0.0.1:9153/health --interval 15 --limit 5

The CLI reads eth_chainId and eth_blockNumber on each endpoint and the HTTP status of the ops health route. Three sequential rounds, two pauses in seconds, five-second socket timeout. HTTPS or loopback HTTP only. Do not supply secrets in paths. See [GenLayer monitoring](https://docs.genlayer.com/validators/monitoring) and [validator setup](https://docs.genlayer.com/validators/setup-guide).

| Exit | Meaning | Operator response |
| --- | --- | --- |
| 0 | Within configured lag and reference progressed | Continue sampling |
| 1 | Lagging, catching up or recovering | Compare another window before intervening |
| 2 | Last health response failed or local height was flat with two consecutive excessive gaps and reference progress | Check local sync logs, connectivity and resource pressure |
| 3 | Bad input, transport failure, chain mismatch, head regression, flat or trailing reference | Verify endpoints and repeat with another reference |

Five blocks is an adjustable example, not a protocol threshold. A short window or a reference jump can produce a false alarm. Lag is signed reference minus local height. This tool does not measure consensus votes, prove finality, calculate reward eligibility or restart anything.

## Validation scope

Five Python unittest methods including a nine-scenario decision matrix and a loopback HTTP fixture passed locally. No live validator performance is claimed. AI-assisted implementation.
