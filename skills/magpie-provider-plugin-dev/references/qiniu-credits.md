# Qiniu Cloud (七牛云) subscription credits

Authoritative source for the `hub-qiniu` channel's 积分 (credits) quota.

## Official endpoint

`GET /v1/subscription/usage` on `api.qnaigc.com`, AK/SK signed (same
`Qiniu <AK>:<sign>` header as the stat endpoints; this endpoint is undocumented
in the public docs — probe for it when a console shows quota the API docs
don't cover). Returns one entry per subscription with:

- `subscription`: `is_active`, `credit_limit_per_week`, `credit_limit_per_month`,
  covered `models[]`, and `model_peak_configs` (off-peak multipliers per model)
- `usage_week`: `window_start` / `window_end` / `consumed_credits` /
  `limit_credits` / `remaining_credits`
- `usage_month`: same shape, sliding month

The weekly numbers match the console digit-for-digit, and `window_end` **is**
the reset point — use the server's window, never compute one. Subscription
quotas refresh **every natural week** (Monday 00:00 Beijing time), not monthly.

## Why fee-based conversion fails

The cost endpoint (`/v3/stat/usage/apikey/cost?type=day|week`) returns
standard-price `fee` (¥) per billing item. Converting `fee × 250000`
(fee / ¥0.000004, i.e. the ¥0.004/K-token base rate — arithmetically identical
to the documented 价格系数 formula) **still does not match the console**: the
official deduction applies off-peak multipliers (DeepSeek-V4/V4.1, GLM-5.3:
×0.3 during 18:00–08:00 Beijing time) and extra price coefficients that only
the server applies. Real machine: plan-key fee ¥72.6 → 18.15 M points vs
console 11.33 M.

The older approach — reverse-computing unit prices from `/v1/market/models`
`pricing_rules_v2` per token — is worse: the price table's `model_id` format
does not match the cost API's, so items silently drop out of the sum. That
undercount (1.85 M vs console 11.33 M) is what a wrong usage card looks like.

Also note: the cost response groups by API key, and a week window can contain
both the subscription key and pay-as-you-go keys — summing all keys overcounts
the subscription quota.

## Rule

Pass `consumed_credits` / `limit_credits` / `remaining_credits` and
`window_end` straight through from `/v1/subscription/usage`. Use fee-based
conversion only as a degraded fallback when the endpoint fails or no
subscription is active — display-only (no limit/percentage) unless the user
manually declares a total.
