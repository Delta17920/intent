# Release policy

The final experiment's interval crosses zero and both guardrails pass. Hybrid V2 leads on the point estimate with **55.4%** win probability. The recommendation is to retain **Lexical V1** for global rollout.

INTENT recommends a global Hybrid rollout when the native win probability reaches **95%**, the credible interval on relative lift lies entirely above zero, and the reconciled local result and guardrails support the change. The release review displays the measured probability, the threshold, and the interval alongside the recommendation.

```powershell
.\scripts\rollout_flagsmith.ps1 -Action Preview -Environment experiment
```

For an explicitly approved conclusion, pass `-Action Finalize -Environment experiment -Variant lexical_v1 -Approve -Reason '<decision>'`. This uses Flagsmith's experiment completion action and verifies the resulting flag. The script checks reconciled counts and permits a Hybrid conclusion only when the release rule supports it.

The development-only `Pilot` action uses the independent storefront flag and feature-scoped beta-merchant segment. Use `-Percentage 10` to allocate 10% of beta identities to Hybrid while the stable merchant receives Lexical. Use `Rollback` to restore the recorded prior state and segment configuration. Both mutations require `-Approve` and a reason. Live storefront Developer view exposes the evaluated merchant policy. [Flagsmith experiment conclusion](https://docs.flagsmith.com/experimentation/analyse-an-experiment#ending-the-experiment)
