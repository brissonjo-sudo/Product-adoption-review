# Contribution

La source canonique est `skills/product-adoption-review/SKILL.md`. Les journaux d'usage
restent hors du dépôt. Une observation ne devient pas une règle sans satisfaire la
rubrique de promotion, recevoir une validation humaine et disposer d'un test de
non-régression. Les scripts doivent rester sans dépendance externe et sans réseau.

Avant une PR : `python -m unittest discover -s tests`, `ruff check .`,
`ruff format --check .`, `mypy` et `mypy --platform win32`.
