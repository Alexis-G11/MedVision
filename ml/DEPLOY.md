# Putting the malaria model on the platform (tasks 6-9)

Do these in order. Step 1 must come before any push, or the history page breaks: the new code reads
database columns that only the migration creates.

## 1. Database migration (once, 2 min)
Supabase dashboard → SQL Editor → New query → paste all of
`supabase/migrations/20261128000000_inference_safety.sql` → **Run**.

Check it worked (should return 3 rows):
```sql
select column_name from information_schema.columns
where table_name = 'analyses' and column_name in ('output_status','status_reasons','inference_details');
```

## 2. Push the exported model (after `bash scripts/finalize.sh`)
```bash
cd ~/Downloads/MedVision
ls -lh backend/model_store/malaria          # model.onnx (~5 MB), model_card.json, ood_stats.npz
git add backend/model_store/malaria
git commit -m "Malaria research model $(python3 -c "import json;print(json.load(open('backend/model_store/malaria/model_card.json'))['version'])")"
git push origin main
```
Render rebuilds the backend (about 5 min); Vercel rebuilds the frontend.

## 3. Check the backend loaded it
Open `https://medvision-v5ec.onrender.com/api/health/ready` (it may take ~1 min to wake up). The malaria model
should be listed as deployed. If not, Render → your service → Logs, and send the error to Claude.

## 4. Live end-to-end test (15 min) on https://med-vision-mocha.vercel.app
Sign in, open **Malaria**, and upload:

| Upload | Expected |
|---|---|
| 3 parasitized cell crops from your **test** folder | Mostly "Parasitized", heatmap on the parasite |
| 3 uninfected cell crops from your **test** folder | Mostly "Uninfected" |
| One cell crop blurred (Preview → Tools → Adjust, or a phone photo of the screen) | A result **or** "Unable to assess" with reasons, never a crash |
| A non-cell photo (e.g. your desk) | "Unable to assess", with reasons listed |

For each: open the result, check the research-only banner, the heatmap toggle, and download the PDF
report. Then check **Model performance → Malaria** shows the model card and safety controls, and the
dashboard counts the "unable to assess" results.

Use test-folder images here only to check the platform works; the reported performance numbers are the
ones from `final_test_report.txt`, not these few uploads.
