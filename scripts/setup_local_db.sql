-- Création du rôle et de la base PostgreSQL pour le développement local.
--
-- Utilisation (en tant que superutilisateur PostgreSQL) :
--   psql -U postgres -f scripts/setup_local_db.sql
--
-- Choisissez un mot de passe local, puis reportez-le dans `.env`
-- (DB_PASSWORD). Ne committez jamais ce fichier `.env`.

CREATE ROLE r2_pedagogie WITH LOGIN PASSWORD 'changez-ce-mot-de-passe';

CREATE DATABASE r2_pedagogie
    OWNER r2_pedagogie
    ENCODING 'UTF8'
    TEMPLATE template0;

-- Droits nécessaires pour que Django puisse créer la base de test
-- (`manage.py test`) : le rôle doit pouvoir créer des bases.
ALTER ROLE r2_pedagogie CREATEDB;

-- Vérification
--   \l r2_pedagogie
--   \du r2_pedagogie
