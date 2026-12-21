# Contributing

Create a branch for one change and identify its milestone. Describe how to reproduce the result, failure conditions, rollback and any unresolved dependency. Add a decision record under decisions/ when the architecture changes.

Run the two offline commands in README.md. For a live test, include a sanitized summary of the observed result and the revision or image digest. Label simulations explicitly. Record any agent suggestion that affected the decision and how it was verified.

Review the staged diff for secrets, internal identifiers, generated inventory and Terraform state. Keep operational data outside this public repository. Report accidental disclosure privately to the repository owner and rotate affected credentials.
