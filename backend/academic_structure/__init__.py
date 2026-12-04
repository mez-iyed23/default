"""Structure académique partagée (P1).

Ce module décrit l'organisation de l'établissement et le rattachement des
personnes. Il est la référence unique pour les autres modules (emploi du temps,
assiduité, ressources).

Point important : deux modules peuvent porter **le même nom** dans deux
parcours différents. L'identité d'un module est donc ``(unité d'enseignement,
code)`` et jamais son libellé.
"""
