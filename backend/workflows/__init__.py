"""Workflows partagés de soumission / validation (P1).

Ce module fournit un circuit unique et auditable pour les demandes qui doivent
être validées par une autorité (création de module, publication d'emploi du
temps, publication de ressources, ...). Les modules métier l'utilisent comme
service ; ils n'implémentent pas leur propre circuit d'approbation.
"""
