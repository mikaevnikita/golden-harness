# Profile smart-contract: Release

1. Deploy to a testnet with the same scripts, verify the source, run the smoke scenarios.
2. **External audit before any mainnet deploy.** An independent auditor reviews the exact
   commit to be deployed. Every finding is fixed (through `/gh-fix`, reviewed again) or
   accepted by the owner and recorded in an ADR (the finding and why we accept it). At acceptance the owner **confirms the audit report path**
   (`docs/release/<change>/audit/<auditor>-<date>.pdf` or a link) and that the audited commit
   equals the deployed one. Without that confirmation the release may go to testnets only.
   This is a release requirement the owner confirms (`/gh-release` step 6); no gate code
   checks it.
   Before it, `/gh-release` writes `docs/release/<change>/audit-package.md` for the auditors
   (goals, scope, build steps, frozen commit, actors, assumptions, open points) from the
   Trail of Bits `audit-prep-assistant` checklist (`.claude/gh/security-kits/release.md`); it changes no code.
3. Mainnet deploy from the scripts, with keys in a hardware wallet, KMS or multisig. Source
   verification follows, then the deployments file is updated, and admin roles move to the
   multisig or timelock.
4. Monitoring is on before funds arrive. A bug bounty is recommended for value at risk.
