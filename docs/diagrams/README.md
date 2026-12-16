# Diagrams

Drawn with [Graphviz](https://graphviz.org). The `.dot` files are the sources; the pictures are in
`../images/`. To redraw after a change:

```bash
dot -Tpng -Gdpi=150 architecture.dot -o ../images/architecture.png
dot -Tpng -Gdpi=150 dispatcher.dot   -o ../images/dispatcher.png
dot -Tpng -Gdpi=150 classes.dot      -o ../images/classes.png
```

The charts (`transport_*.png`, `exp_*.png`) come from `python -m esp32.tester plot` and
`python -m analysis.experiments plot`.
