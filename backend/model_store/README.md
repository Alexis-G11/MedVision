# Model store

Each module has a folder here. The API loads a model at startup when the folder
contains a `model_card.json` and the weights file it names.

```
model_store/
  malaria/
    model_card.json      # contract: labels, preprocessing, threshold, evaluation
    model.pt             # weights (state_dict, TorchScript, or .onnx)
```

Until `malaria/model_card.json` exists, the Malaria module shows
"Model not deployed" and refuses uploads. It never returns made-up results.

## Deploying the malaria model

1. Finish training and freeze your tuning decisions on the **validation** set.
2. Run the final evaluation on the **test** set once.
3. Copy `model_card.example.json` to `malaria/model_card.json` and fill in
   every value from your notebooks: input size, interpolation, normalisation
   constants (with the reason you chose them), threshold, labels in the exact
   order your network outputs them, dataset split counts, training history and
   test metrics.
4. Put the weights next to it and restart the API.
5. Check `GET /api/modules` (or the Model performance page) shows `deployed`.

For `framework: "pytorch"` put the network class in
`app/ml/architectures/<file>.py` and point `architecture` at it
(`"<file>:<ClassName>"`). This is the only framework that supports Grad-CAM;
set `gradcam.target_layer` to your last convolutional layer's attribute path.

Weights are not committed to git (see `.gitignore`). Record their SHA-256 in
your research log and in `training.weights_sha256`.
