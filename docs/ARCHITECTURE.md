# Architecture

```
Browser (React)
  │  Supabase Auth (email/password) ──► Supabase Auth
  │  Authorization: Bearer <user JWT>
  ▼
FastAPI backend ───────────────► Supabase Postgres (PostgREST, secret key)
  │  verifies JWT (JWKS / HS256)  Supabase Storage (private bucket)
  │  runs model inference         Anthropic Messages API (assistant)
  ▼
model_store/<module>/model_card.json + weights
```

## Why the backend sits between the browser and Supabase

- Inference must run server-side next to the model weights.
- Images go to a **private** bucket; the browser only ever gets short-lived signed URLs.
- Every write is audited in `audit_events`.
- The browser holds only the publishable key; the secret key never leaves the server.

The backend uses the Supabase secret key, which bypasses Row Level Security, so
every query filters by the authenticated user's id. RLS policies in the migration
are a second layer in case a table is ever queried with a user token.

## The model card contract

`backend/app/ml/model_card.py` defines the JSON the platform needs from a trained
model: labels and their output order, output type (single sigmoid logit or softmax),
decision threshold, and the complete preprocessing recipe (input size, interpolation,
colour mode, scaling, channel mean/std). `app/ml/preprocessing.py` applies that recipe
with Pillow and NumPy, so inference reproduces the notebook pipeline exactly and no
preprocessing constant is hard-coded in the API.

Supported frameworks:

| `framework` | Weights | Grad-CAM |
|---|---|---|
| `pytorch` | `state_dict` + class in `app/ml/architectures/` | yes (`gradcam.target_layer`) |
| `torchscript` | `torch.jit.save` file | no |
| `onnx` | `.onnx` file, needs `onnxruntime` | no |

If no card is present the module reports `not_deployed` and refuses uploads. If a
card fails validation or the weights fail to load, it reports `error` with the reason.
The API never fabricates a prediction.

## Request flow: POST /api/analyses

1. Verify the user's JWT; check the module is `live` and its model `deployed`.
2. Rate-limit per user; validate content type and size; decode with Pillow (bomb-guarded).
3. Run preprocessing + inference (+ Grad-CAM) in a worker thread.
4. Upload the original and overlay to `analysis-images/<user>/<analysis>/`.
5. Insert the `analyses` row, create a notification, write an audit event.
6. Return the result with signed image URLs.

## Assistant

`/api/assistant/conversations/{id}/messages` streams Server-Sent Events. The system
prompt describes the platform's modules, states the guardrails (research outputs, not
diagnoses; no treatment advice; only facts from the provided context), and, when the
conversation is linked to an analysis, includes that analysis's label, probabilities,
model version, review and the model card's published metrics and limitations as text.
Images are never sent to the assistant.

## Scaling notes

- The rate limiter is per process. Behind several instances, add a gateway limit.
- Dashboard aggregates are computed in Python from up to 5,000 rows per user; move them
  to a SQL view or RPC if a user exceeds that.
- Inference is synchronous within the request. For larger models or GPU servers, move it
  to a job queue and poll.
