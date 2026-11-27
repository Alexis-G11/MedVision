"""Network architectures for framework="pytorch" model cards.

Put each architecture you design during model development in its own file in
this package, e.g. ``malaria_cnn.py`` containing ``class MalariaCNN(nn.Module)``,
then reference it from the model card as ``"architecture": "malaria_cnn:MalariaCNN"``.

Contract the platform relies on:
  * ``forward(x)`` receives a float32 tensor shaped [batch, C, H, W] produced by
    the preprocessing block of the model card.
  * It returns raw logits: shape [batch, 1] for ``output: "sigmoid_logit"`` or
    [batch, n_labels] for ``output: "softmax_logits"``.
  * The constructor accepts the keyword arguments in ``architecture_kwargs``.
"""
