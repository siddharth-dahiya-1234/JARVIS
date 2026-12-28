# Required repository branch protection

The GitHub connector available to this development session can read repository files and CI runs but does not have repository-administration permission to create or verify branch-protection rules. Do not treat this document as proof that protection is enabled.

A repository owner must configure protection for both `main` and `release/*`:

1. Require a pull request before merging.
2. Require these status checks:
   - Backend CI / backend
   - Desktop Frontend CI / frontend
   - Native Desktop CI / windows-native
   - Security and Supply Chain / secret-and-artifact-scan
   - Security and Supply Chain / dependency-and-license-audit
- Security and Supply Chain / rust-dependency-audit
3. Require the branch to be up to date before merging.
4. Require at least one approval where collaborators are available; dismiss stale approvals after new commits.
5. Require conversation resolution.
6. Block force pushes and branch deletion.
7. Restrict direct pushes to protected release branches.
8. Keep administrators subject to the rules where practical.

After configuration, verify the rules in GitHub Settings → Rules → Rulesets (or Branches → Branch protection rules) and record the ruleset name and verification date here.

**Current status:** not verified; administrative API access was denied to this session.
