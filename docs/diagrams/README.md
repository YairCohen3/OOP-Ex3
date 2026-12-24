# Diagrams

The diagrams are drawn with [Graphviz](https://graphviz.org). The `.dot` files here are the
sources, and the pictures are in `../images/`. To redraw them after a change:

```bash
dot -Tpng -Gdpi=150 architecture.dot -o ../images/architecture.png
dot -Tpng -Gdpi=150 dispatcher.dot   -o ../images/dispatcher.png
dot -Tpng -Gdpi=150 classes.dot      -o ../images/classes.png
```

The charts are made by code: `transport_*.png` by `python -m esp32.tester plot`, and `exp_*.png` by
`python -m analysis.experiments plot`.
