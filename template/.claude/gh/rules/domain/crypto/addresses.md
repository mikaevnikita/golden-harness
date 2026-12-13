# Rule pack: addresses and networks

For components that accept, store or display blockchain addresses.

## Rules
1. **Validate every address for its chain**: EIP-55 checksum for EVM (reject a wrong-checksum
   mixed-case address), Bech32/Bech32m and Base58Check for Bitcoin, Base58 32-byte public key
   for Solana. Reject an address of another chain.
2. **Store normalised**: EVM addresses lower-case (or checksummed consistently) with the chain
   id; comparisons on the normalised form.
3. **Chain id everywhere**: every address, transaction and deposit record carries the chain id
   (EIP-155 for EVM). Signing uses the chain id, so a transaction cannot be replayed on another
   chain.
4. **Wrong-network protection**: the UI and API name the network explicitly; a withdrawal to an
   address valid on several EVM chains asks for (or fixes) the network; testnet and mainnet
   configurations cannot be mixed (different config files, startup check of the node's chain
   id).
5. **Memos / destination tags** required by some chains or exchanges are validated and stored;
   a missing required memo blocks the withdrawal.
6. **Address book / allow-list** for withdrawals where the specs ask, with a cool-down for new
   entries (`key-management.md`).
7. Show addresses in full or with both ends visible; never truncate only the end.

## Required tests
- `RT:domain/crypto/addresses/checksum` — valid, wrong-checksum, wrong-length and other-chain
  addresses for each supported chain.
- `RT:domain/crypto/addresses/node-chain-id` — the service refuses to start when the node's
  chain id differs from the configured one.
- `RT:domain/crypto/addresses/replay-protection` — signed transactions carry the configured
  chain id.
- `RT:domain/crypto/addresses/memo-required` — a withdrawal without a required memo is refused.

## Tooling
- Address validation from an approved library (viem/ethers `getAddress`, bitcoinjs, solana
  web3 `PublicKey`); no hand-written regex for checksums. Otherwise review only.

## Review checklist
- Every address input validated for its chain.
- Chain id stored and checked at startup.
