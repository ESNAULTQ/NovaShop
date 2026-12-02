\set ON_ERROR_STOP on

CREATE SCHEMA IF NOT EXISTS oltp;

CREATE TABLE IF NOT EXISTS oltp.categories (
    categorie_id bigint PRIMARY KEY CHECK (categorie_id > 0),
    libelle varchar(150) NOT NULL CHECK (btrim(libelle) <> ''),
    updated_at timestamp without time zone NOT NULL,
    date_traitement timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS oltp.clients (
    client_id bigint PRIMARY KEY CHECK (client_id > 0),
    nom varchar(100) NOT NULL CHECK (btrim(nom) <> ''),
    prenom varchar(100) NOT NULL CHECK (btrim(prenom) <> ''),
    email varchar(254) NOT NULL CHECK (btrim(email) <> ''),
    telephone varchar(30),
    adresse varchar(255) NOT NULL CHECK (btrim(adresse) <> ''),
    ville varchar(100) NOT NULL CHECK (btrim(ville) <> ''),
    code_postal char(5) NOT NULL CHECK (code_postal ~ '^[0-9]{5}$'),
    date_naissance date NOT NULL,
    updated_at timestamp without time zone NOT NULL,
    date_traitement timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS oltp.produits (
    produit_id bigint PRIMARY KEY CHECK (produit_id > 0),
    libelle varchar(200) NOT NULL CHECK (btrim(libelle) <> ''),
    categorie_id bigint NOT NULL REFERENCES oltp.categories(categorie_id),
    prix numeric(12,2) NOT NULL CHECK (prix > 0),
    updated_at timestamp without time zone NOT NULL,
    date_traitement timestamp with time zone NOT NULL
);

CREATE TABLE IF NOT EXISTS oltp.ventes (
    vente_id bigint PRIMARY KEY CHECK (vente_id > 0),
    date_vente date NOT NULL,
    client_id bigint NOT NULL REFERENCES oltp.clients(client_id),
    produit_id bigint NOT NULL REFERENCES oltp.produits(produit_id),
    quantite integer NOT NULL CHECK (quantite > 0),
    montant numeric(14,2) NOT NULL CHECK (montant >= 0),
    date_traitement timestamp with time zone NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_produits_categorie_id
    ON oltp.produits(categorie_id);
CREATE INDEX IF NOT EXISTS idx_ventes_client_id
    ON oltp.ventes(client_id);
CREATE INDEX IF NOT EXISTS idx_ventes_produit_id
    ON oltp.ventes(produit_id);
CREATE INDEX IF NOT EXISTS idx_ventes_date_vente
    ON oltp.ventes(date_vente);

COMMENT ON SCHEMA oltp IS 'Base opérationnelle nettoyée de NovaShop';
COMMENT ON COLUMN oltp.clients.updated_at IS 'Horodatage de dernière modification fourni par la source';
COMMENT ON COLUMN oltp.clients.date_traitement IS 'Horodatage réel du dernier chargement ETL';

